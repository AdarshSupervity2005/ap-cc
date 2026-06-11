# src/app/core/background_tasks.py
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Any
from datetime import datetime
import traceback

from app.db.session import SessionLocal
from app.db import models
from app.modules.ingestion import service as ingestion_service
from app.modules.ingestion import extractor
# ### --- MODIFICATION: Import the entire csv_processor module --- ###
from app.modules.ingestion import csv_processor
from app.modules.matching import engine as matching_engine
from app.config import PARALLEL_WORKERS

# ### --- FIX: Make job progress updates more robust for SQLite --- ###
def update_job_progress(
    job_id: int, processed_count: int, total_files: int, status: str = "processing"
):
    """
    Updates job progress in a new, isolated database session to avoid locking issues with SQLite.
    """
    db = None
    try:
        # Create a new session specifically for this update
        db = SessionLocal()
        job = db.query(models.Job).filter_by(id=job_id).first()
        if job:
            job.status = status
            job.processed_files = processed_count
            job.total_files = total_files
            db.commit()
    except Exception as e:
        print(f"  -> ⚠️  Warning: Could not update job progress due to an error: {e}")
        if db:
            db.rollback()
    finally:
        if db:
            db.close()
# ### --- END FIX --- ###


# ### --- MODIFICATION: Refactor PDF processing helper --- ###
def process_pdf_in_parallel(pdf_info: Dict[str, Any]) -> Dict[str, Any]:
    """
    A helper for parallel processing. It first classifies the PDF, then
    performs targeted extraction using the correct prompt.
    """
    try:
        # Stage 1: Classify
        doc_type = extractor.classify_pdf(
            pdf_info["content"], job_id=pdf_info.get("job_id"), filename=pdf_info["filename"]
        )
        if not doc_type or doc_type not in [e.value for e in models.DocumentTypeEnum]:
            return {"filename": pdf_info["filename"], "status": "error", "message": f"Could not determine a valid document type. AI returned: '{doc_type}'"}

        # Stage 2: Select Prompt and Extract
        prompt = ""
        if doc_type == "Invoice":
            with SessionLocal() as db_for_prompt:
                prompt = ingestion_service.build_extraction_prompt(db_for_prompt)
        elif doc_type == "Contract":
            prompt = ingestion_service.PROMPT_CONTRACT
        elif doc_type == "QualityControlReport":
            prompt = ingestion_service.PROMPT_QC_REPORT
        else:
            # For PO/GRN PDFs or 'Other', we don't extract structured data from PDF
            return {"filename": pdf_info["filename"], "status": "info", "message": f"Document classified as '{doc_type}', which is not configured for PDF extraction."}

        extracted_data = extractor.extract_data_from_pdf(
            pdf_info["content"], prompt, job_id=pdf_info.get("job_id"), filename=pdf_info["filename"]
        )

        if not extracted_data:
            return {"filename": pdf_info["filename"], "status": "error", "message": "AI data extraction failed - no data returned"}

        extracted_data["file_path"] = pdf_info["filename"]
        is_valid, error_message = ingestion_service.validate_required_fields(extracted_data, doc_type)
        if not is_valid:
            return {"filename": pdf_info["filename"], "status": "error", "message": error_message, "raw_data": extracted_data}

        return {"filename": pdf_info["filename"], "status": "success", "extracted_data": extracted_data}

    except Exception as e:
        return {"filename": pdf_info["filename"], "status": "error", "message": f"Critical error in thread: {e}"}


# ### --- MODIFICATION: Complete refactor of the main orchestrator function --- ###
def process_uploaded_documents(job_id: int, files_data: List[Dict[str, Any]]):
    job_final_status = "completed"
    job_summary = []
    processed_count = 0
    total_files = len(files_data)
    update_job_progress(job_id, 0, total_files)

    try:
        # 1. Triage files by type
        master_csv_files = [f for f in files_data if any(mc in f["filename"].lower() for mc in ["vendor_master", "taxcode_master", "paymentterms_master", "companycode_master"])]
        transactional_csv_files = [f for f in files_data if f["filename"].lower().endswith(".csv") and f not in master_csv_files]
        pdf_files = [f for f in files_data if f["filename"].lower().endswith(".pdf")]

        # 2. Process Master Data CSVs FIRST
        with SessionLocal() as db:
            try:
                saved_master_count = csv_processor.process_and_save_master_data_csvs(db, master_csv_files, job_id)
                processed_count += len(master_csv_files)
                update_job_progress(job_id, processed_count, total_files, status="processing_masters")
                job_summary.append({"filename": "Master Data", "status": "success", "message": f"Processed {saved_master_count} new master records."})
            except Exception as e:
                db.rollback()
                job_summary.append({"filename": "Master Data", "status": "error", "message": f"Master data processing failed: {e}"})

        # 3. Process Transactional CSVs (PO/GRN)
        with SessionLocal() as db:
            try:
                _, transactional_summaries = csv_processor.process_and_save_transactional_csvs(db, transactional_csv_files, job_id)
                job_summary.extend(transactional_summaries)
                processed_count += len(transactional_csv_files)
                update_job_progress(job_id, processed_count, total_files, status="processing_transactions")
            except Exception as e:
                db.rollback()
                job_summary.append({"filename": "Transactional Data", "status": "error", "message": f"Transactional data processing failed: {e}"})

        # 4. Process PDFs in parallel
        pdf_results = []
        if pdf_files:
            for pdf_info in pdf_files:
                pdf_info["job_id"] = job_id
            
            with ThreadPoolExecutor(max_workers=PARALLEL_WORKERS) as executor:
                future_to_pdf = {executor.submit(process_pdf_in_parallel, pdf_info): pdf_info for pdf_info in pdf_files}
                for future in as_completed(future_to_pdf):
                    pdf_results.append(future.result())

        # 5. Save PDF results sequentially
        successful_extractions = [res["extracted_data"] for res in pdf_results if res.get("status") == "success"]
        failed_extractions = [res for res in pdf_results if res.get("status") != "success"]
        all_invoice_ids_to_match = []

        with SessionLocal() as db:
            for doc_data in successful_extractions:
                doc_type = doc_data.get("document_type")
                save_func_map = {
                    "Invoice": ingestion_service._save_invoice_from_dict,
                    "Contract": ingestion_service._save_contract_from_dict,
                    "QualityControlReport": ingestion_service._save_qc_report_from_dict,
                }
                save_func = save_func_map.get(doc_type)

                if save_func:
                    saved_obj, err_msg = save_func(db, doc_data, job_id)
                    if saved_obj and doc_type == "Invoice":
                        db.flush()
                        all_invoice_ids_to_match.append(saved_obj.id)
                    
                    job_summary.append({
                        "filename": doc_data["file_path"],
                        "status": "error" if err_msg else "success",
                        "message": err_msg or f"Successfully ingested as {doc_type}",
                        "document_type": doc_type,
                    })
                else:
                     job_summary.append({"filename": doc_data["file_path"], "status": "info", "message": f"No save function for type '{doc_type}'.", "document_type": doc_type})
            
            for failure in failed_extractions:
                db.add(models.FailedIngestion(
                    job_id=job_id, filename=failure["filename"],
                    document_type=failure.get("extracted_data", {}).get("document_type", "Unknown"),
                    raw_data=failure.get("raw_data", {}), error_message=failure["message"]
                ))
                job_summary.append(failure)
            
            processed_count += len(pdf_files)
            update_job_progress(job_id, processed_count, total_files, status="saving_pdfs")
            db.commit()

        # 6. Run Matching Engine for new invoices
        if all_invoice_ids_to_match:
            update_job_progress(job_id, total_files, total_files, status="matching")
            with SessionLocal() as db:
                for inv_id in all_invoice_ids_to_match:
                    matching_engine.run_match_for_invoice(db, inv_id)

    except Exception as e:
        print(f"CRITICAL ERROR during background job {job_id}: {traceback.format_exc()}")
        job_final_status = "failed"
        job_summary.append({"filename": "System Error", "status": "error", "message": "A critical error occurred during orchestration."})

    # 7. Finalize Job
    with SessionLocal() as db_final:
        job = db_final.query(models.Job).filter_by(id=job_id).first()
        if job:
            job.status = job_final_status
            job.completed_at = datetime.utcnow()
            job.summary = sorted(job_summary, key=lambda x: x.get("filename", ""))
            job.processed_files = total_files
            db_final.commit()

    print(f"✅ Job ID: {job_id} finalized with status '{job_final_status}'.")
