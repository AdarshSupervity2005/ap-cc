# src/app/modules/ingestion/csv_processor.py
import pandas as pd
import io
from typing import List, Dict, Tuple
from sqlalchemy.orm import Session

from app.db import models
from . import service as ingestion_service

def process_and_save_master_data_csvs(db: Session, csv_files: List[Dict], job_id: int) -> int:
    if not csv_files:
        return 0

    print(f"🗂️  Processing {len(csv_files)} Master Data CSV files...")
    saved_count = 0

    for file_info in csv_files:
        filename = file_info["filename"].lower()
        content_buffer = io.BytesIO(file_info['content'])
        
        try:
            df = pd.read_csv(content_buffer)
            if "vendor_master" in filename:
                for _, row in df.iterrows():
                    vendor_id = str(row['VendorID'])
                    if not db.query(models.VendorMaster).filter_by(vendor_id=vendor_id).first():
                        db.add(models.VendorMaster(vendor_id=vendor_id, vendor_name=row['VendorName'], gstin=row['VendorGSTIN']))
                        saved_count += 1
            elif "taxcode_master" in filename:
                for _, row in df.iterrows():
                    tax_code = str(row['TaxCode'])
                    if not db.query(models.TaxCodeMaster).filter_by(tax_code=tax_code).first():
                        db.add(models.TaxCodeMaster(tax_code=tax_code, total_tax_rate=float(row['TotalTaxRate']), cgst_rate=float(row.get('CGST_Rate', (float(row['TotalTaxRate']) / 2))), sgst_rate=float(row.get('SGST_Rate', (float(row['TotalTaxRate']) / 2)))))
                        saved_count += 1
            elif "paymentterms_master" in filename:
                for _, row in df.iterrows():
                    term_code = str(row['PaymentTermCode'])
                    if not db.query(models.PaymentTermsMaster).filter_by(payment_term_code=term_code).first():
                        db.add(models.PaymentTermsMaster(payment_term_code=term_code, days=int(row['Days'])))
                        saved_count += 1
            elif "companycode_master" in filename:
                for _, row in df.iterrows():
                    company_code = str(row['Master_Company_Code'])
                    if not db.query(models.CompanyCodeMaster).filter_by(company_code=company_code).first():
                        db.add(models.CompanyCodeMaster(company_code=company_code, company_name=row.get('Master_Company_Name'), gstin=row['Master_GSTIN']))
                        saved_count += 1
                        
        except KeyError as e:
            print(f"  ❌ ERROR: Could not process '{file_info['filename']}' due to a missing column. Expected {e}. Available: {list(df.columns)}")
            continue
        except Exception as e:
            print(f"  ⚠️  Error processing master data file {file_info['filename']}: {e}")
            continue
    
    if saved_count > 0:
        db.commit()
    print(f"  ✅ Master data processing complete. Saved {saved_count} new records.")
    return saved_count

def _group_files(csv_files: List[Dict]) -> Dict[str, Dict[str, pd.DataFrame]]:
    grouped = {}
    for file_info in csv_files:
        filename = file_info["filename"]
        content_buffer = io.BytesIO(file_info['content'])
        try:
            df = pd.read_csv(content_buffer)
        except Exception as e:
            print(f"Could not read CSV {filename}: {e}")
            continue

        if "PO_Header" in filename: key = filename.replace("_Header.csv", ""); grouped.setdefault(key, {})["header"] = df
        elif "PO_LineItem" in filename: key = filename.replace("_LineItem.csv", ""); grouped.setdefault(key, {})["items"] = df
        elif "GRN_Header" in filename: key = filename.replace("_Header.csv", ""); grouped.setdefault(key, {})["header"] = df
        elif "GRN_LineItem" in filename: key = filename.replace("_LineItem.csv", ""); grouped.setdefault(key, {})["items"] = df
    return grouped

# ### --- FIX: Simplify and correct the entire PO processing logic --- ###
def _process_po_group(header_df: pd.DataFrame, items_df: pd.DataFrame) -> List[Dict]:
    processed_pos = []
    # Ensure join key is the same data type
    header_df['Purchasing Document'] = header_df['Purchasing Document'].astype(str)
    items_df['Purchasing Document'] = items_df['Purchasing Document'].astype(str)
    
    # Iterate over each PO header
    for _, header_row in header_df.iterrows():
        po_number = header_row['Purchasing Document']
        
        # Filter line items for the current PO
        po_line_items_df = items_df[items_df['Purchasing Document'] == po_number]
        
        po_dict = {
            "po_number": po_number,
            "vendor_name": header_row.get("Name 1"), # Use correct vendor name column
            "header_data": header_row.to_dict(),
            "line_items": po_line_items_df.to_dict("records"),
            "source_type": "csv_import",
        }
        processed_pos.append(po_dict)
    return processed_pos

# ### --- FIX: Simplify and correct the entire GRN processing logic --- ###
def _process_grn_group(header_df: pd.DataFrame, items_df: pd.DataFrame) -> List[Dict]:
    processed_grns = []
    # Ensure join keys are the same data type
    header_df['Material Document'] = header_df['Material Document'].astype(str)
    items_df['Material Document'] = items_df['Material Document'].astype(str)

    for _, header_row in header_df.iterrows():
        grn_number = header_row['Material Document']
        grn_line_items_df = items_df[items_df['Material Document'] == grn_number]

        grn_dict = {
            "grn_number": grn_number,
            "po_number": header_row.get('Reference'),
            "header_data": header_row.to_dict(),
            "line_items": grn_line_items_df.to_dict("records"),
            "source_type": "csv_import",
        }
        processed_grns.append(grn_dict)
    return processed_grns

def process_and_save_transactional_csvs(db: Session, csv_files: List[Dict], job_id: int) -> Tuple[int, List[Dict]]:
    if not csv_files: return 0, []
    print(f"🗂️  Processing {len(csv_files)} Transactional CSV files...")
    grouped_dfs = _group_files(csv_files)
    saved_count = 0
    job_summaries = []
    for key, group in grouped_dfs.items():
        if "header" not in group or "items" not in group: continue
        try:
            doc_type = "PurchaseOrder" if "PO" in key else "GoodsReceiptNote"
            process_func = _process_po_group if doc_type == "PurchaseOrder" else _process_grn_group
            processed_docs = process_func(group["header"], group["items"])
            for doc_data in processed_docs:
                save_func = ingestion_service._save_po_from_dict if doc_type == "PurchaseOrder" else ingestion_service._save_grn_from_dict
                doc_id_key = "po_number" if doc_type == "PurchaseOrder" else "grn_number"
                _, err = save_func(db, doc_data, job_id)
                doc_id = doc_data.get(doc_id_key)
                job_summaries.append({"filename": key, "status": "error" if err else "success", "message": err or f"Ingested {doc_type} {doc_id}", "document_type": doc_type, "extracted_id": doc_id})
                if not err: saved_count += 1
        except Exception as e:
            print(f"  ❌ CRITICAL ERROR processing group '{key}': {e}")
            job_summaries.append({"filename": key, "status": "error", "message": f"Critical failure: {e}"})

    if saved_count > 0: db.commit()
    print(f"  ✅ Transactional CSV processing complete. Saved {saved_count} documents.")
    return saved_count, job_summaries
