# src/app/modules/ingestion/service.py
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from typing import Dict, Tuple, List, Any
from datetime import datetime, date

from app.db import models
from app.modules.ingestion import extractor
from app.utils import unit_converter
from thefuzz import process as fuzzy_process

# ### --- NEW: Specific Prompts for Each Document Type --- ###

PROMPT_CONTRACT = """You are an expert paralegal specializing in commercial supply agreements. Your task is to dissect the provided contract and extract key information into a structured JSON format.

**CRITICAL JSON FORMATTING REQUIREMENTS:**
- Your response MUST be ONLY a valid JSON object.
- ALL property names and string values MUST be wrapped in double quotes.
- Use ONLY double quotes, never single quotes.
- Ensure NO trailing commas.
- Escape quotes within string values with a backslash: \\".

**Critical Extraction Rules:**
1.  **Document Type:** MUST be "Contract".
2.  **Contract ID:** Find a unique identifier for the contract. If none exists, generate one from the vendor name and effective date.
3.  **Vendor Name:** Extract the primary vendor/supplier name (e.g., 'M/S PRITHAVI REALCON & TRANSPORTATION').
4.  **Vendor GSTIN:** Find the vendor's GSTIN number. It is critical for linking.
5.  **Source Mine:** Find the specified mine or source location (e.g., 'Gevra').
6.  **Guaranteed GCV:** Locate the guaranteed Gross Calorific Value (GCV), which should be a number (e.g., 3800).
7.  **Transportation Rate:** Find the rate for transportation, which should be a number (e.g., 765.00).
8.  **Payment Terms:** Extract the full text of the payment terms (e.g., 'Sixty (60) days').
9.  **Penalty Logic:** This is crucial. Find the clause for quality penalties and structure it as a JSON object. For example: `{"threshold_gcv": 3700, "rate_per_cv": 0.50, "description": "Below 3700 Rs. 0.50 per CV..."}`.

**EXACT JSON FORMAT REQUIRED:**
{"document_type": "Contract", "contract_id": "VALUE", "vendor_name": "VALUE", "vendor_gstin": "VALUE", "source_mine": "VALUE", "guaranteed_gcv": NUMBER, "transportation_rate": NUMBER, "payment_terms_description": "VALUE", "penalty_logic": {"threshold_gcv": NUMBER, "rate_per_cv": NUMBER, "description": "VALUE"}}
"""

PROMPT_QC_REPORT = """You are a meticulous lab data entry specialist. Your task is to accurately transcribe the data from a Quality Control report into a structured JSON.

**CRITICAL JSON FORMATTING REQUIREMENTS:**
- Your response MUST be ONLY a valid JSON object.
- ALL property names and string values MUST be wrapped in double quotes.
- Use ONLY double quotes, never single quotes.
- Ensure NO trailing commas.

**Critical Extraction Rules:**
1.  **Document Type:** MUST be "QualityControlReport".
2.  **RR Number:** The most important field. Find the "RR Number" (e.g., 461000244). This is the unique identifier.
3.  **Actual GCV:** Find the final, actual Gross Calorific Value (GCV), which must be a number (e.g., 3859).
4.  **Analysis Data:** Create a JSON object named `analysis_data`. For every other metric in the report, create a key-value pair inside this object (e.g., `"Ash %": 10.5`).

**EXACT JSON FORMAT REQUIRED:**
{"document_type": "QualityControlReport", "rr_number": "VALUE", "actual_gcv": NUMBER, "analysis_data": {"Ash %": NUMBER, "Moisture %": NUMBER}}
"""


def build_extraction_prompt(db: Session) -> str:
    base_prompt = """You are an elite Accounts Payable data extraction engine. Your task is to analyze the attached document with extreme precision and return ONLY a single, minified JSON object.

**CRITICAL JSON FORMATTING REQUIREMENTS:**
- Your response MUST be ONLY a valid JSON object.
- ALL property names and string values MUST be wrapped in double quotes.
- Use ONLY double quotes, never single quotes.
- NO trailing commas.
- Escape quotes within string values with a backslash: \\".

**CRITICAL EXTRACTION RULES:**
1.  **Document Type:** MUST be "Invoice".
2.  **PO Number Field:** The `related_po_numbers` field MUST ALWAYS be an array of strings. Even if only one PO number is found, return it inside an array, like `["1200979460"]`. Do NOT include item numbers, slashes, or any other text (e.g., do NOT return "1200979460/2").
3.  **Data Typing & Focus:** Dates MUST be "YYYY-MM-DD". Numbers MUST be pure numeric types. Extract from the main Tax Invoice only.

**EXACT JSON FORMAT REQUIRED - Follow this structure precisely:**
"""
    configs = (
        db.query(models.ExtractionFieldConfiguration)
        .filter_by(is_enabled=True, document_type=models.DocumentTypeEnum.Invoice)
        .all()
    )
    # Base fields
    schema_fields = [f'"{c.field_name}": "..."' for c in configs]
    # Add new fields to the schema example
    new_fields = [
        '"rr_number": "..."', '"vendor_gstin": "..."', '"billed_to_gstin": "..."',
        '"hsn_sac_code": "..."', '"rate": "..."', '"cgst_rate": "..."', '"sgst_rate": "..."'
    ]
    line_item_fields = '"line_items": [{"description": "...", "quantity": "...", "unit_price": "...", "line_total": "..."}]'

    all_fields = schema_fields + new_fields + [line_item_fields]

    return base_prompt + f'{{"document_type": "Invoice", {", ".join(all_fields)}}}'


# --- Helper and Preparation Functions ---


def convert_string_to_date(date_string: str | None) -> date | None:
    if not date_string:
        return None
    try:
        return datetime.strptime(date_string, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        # Try another common format
        try:
            return datetime.strptime(date_string, "%d-%m-%Y").date()
        except (ValueError, TypeError):
            return None


def validate_required_fields(extracted_data: Dict, doc_type: str) -> Tuple[bool, str]:
    required_fields = {
        "PurchaseOrder": "po_number",
        "GoodsReceiptNote": "grn_number",
        "Invoice": "invoice_id",
        "Contract": "contract_id",
        "QualityControlReport": "rr_number",
    }
    required_field = required_fields.get(doc_type)
    if required_field and not extracted_data.get(required_field):
        return False, f"{doc_type} is missing required field: {required_field}"
    return True, ""


def prepare_po_data(extracted_data: Dict) -> Dict:
    return {
        "po_number": str(extracted_data.get("po_number")) if extracted_data.get("po_number") else None,
        "vendor_name": extracted_data.get("vendor_name"),
        "order_date": convert_string_to_date(extracted_data.get("order_date")),
        "grand_total": extracted_data.get("grand_total"),
        "header_data": extracted_data.get("header_data"),
        "line_items": extracted_data.get("line_items"),
        "raw_data_payload": extracted_data,
        "source_type": extracted_data.get("source_type", "pdf_extraction"),
    }


def prepare_grn_data(extracted_data: Dict) -> Dict:
    return {
        "grn_number": str(extracted_data.get("grn_number")) if extracted_data.get("grn_number") else None,
        "po_number": str(extracted_data.get("po_number")) if extracted_data.get("po_number") else None,
        "received_date": convert_string_to_date(extracted_data.get("received_date")),
        "header_data": extracted_data.get("header_data"),
        "line_items": extracted_data.get("line_items"),
        "raw_data_payload": extracted_data,
        "source_type": extracted_data.get("source_type", "pdf_extraction"),
    }


def prepare_invoice_data(extracted_data: Dict, job_id: int) -> Dict:
    line_items = extracted_data.get("line_items", [])
    if line_items and isinstance(line_items, list):
        extracted_data["line_items"] = [
            unit_converter.normalize_item(item) for item in line_items
        ]

    # ### --- MODIFICATION: Prepare new fields for saving --- ###
    return {
        "invoice_id": extracted_data.get("invoice_id"),
        "vendor_name": extracted_data.get("vendor_name"),
        "invoice_date": convert_string_to_date(extracted_data.get("invoice_date")),
        "due_date": convert_string_to_date(extracted_data.get("due_date")),
        "subtotal": extracted_data.get("subtotal"),
        "tax": extracted_data.get("tax"),
        "grand_total": extracted_data.get("grand_total"),
        "line_items": extracted_data.get("line_items"),
        "related_po_numbers": extracted_data.get("related_po_numbers", []),
        "job_id": job_id,
        "status": models.DocumentStatus.ingested,
        # New fields being added
        "rr_number": extracted_data.get("rr_number"),
        "vendor_gstin": extracted_data.get("vendor_gstin"),
        "billed_to_gstin": extracted_data.get("billed_to_gstin"),
        "hsn_sac_code": extracted_data.get("hsn_sac_code"),
        "rate": extracted_data.get("rate"),
        "cgst_rate": extracted_data.get("cgst_rate"),
        "sgst_rate": extracted_data.get("sgst_rate"),
    }
    # ### --- END MODIFICATION --- ###


# ### --- NEW SAVE FUNCTIONS --- ###
# ### --- DEFINITIVE FIX: Link contract to vendor during ingestion --- ###
def _save_contract_from_dict(
    db: Session, contract_data: Dict[str, Any], job_id: int
) -> Tuple[models.Contract | None, str | None]:
    contract_id = contract_data.get("contract_id")
    if not contract_id:
        return None, "Missing contract_id"
    if db.query(models.Contract).filter_by(contract_id=contract_id).first():
        return None, f"Contract {contract_id} already exists."
    try:
        new_contract = models.Contract(
            contract_id=contract_id,
            vendor_name=contract_data.get("vendor_name"),
            source_mine=contract_data.get("source_mine"),
            guaranteed_gcv=contract_data.get("guaranteed_gcv"),
            penalty_logic=contract_data.get("penalty_logic"),
            payment_terms_description=contract_data.get("payment_terms_description"),
            transportation_rate=contract_data.get("transportation_rate"),
            file_path=contract_data.get("file_path"),
            raw_data_payload=contract_data,
        )

        # --- Linking Logic ---
        extracted_vendor_name = contract_data.get("vendor_name")
        if extracted_vendor_name:
            all_vendors = db.query(models.VendorMaster).all()
            vendor_name_map = {v.vendor_name: v.id for v in all_vendors}
            
            # Use fuzzy matching to find the best vendor match despite typos
            best_match = fuzzy_process.extractOne(extracted_vendor_name, vendor_name_map.keys())
            
            # If we have a high-confidence match, link the contract
            if best_match and best_match[1] > 85: # Using a confidence score of 85
                matched_vendor_id = vendor_name_map[best_match[0]]
                new_contract.vendor_id = matched_vendor_id
                print(f"  -> Linked contract {contract_id} to vendor '{best_match[0]}' with confidence {best_match[1]}")

        db.add(new_contract)
        return new_contract, None
    except Exception as e:
        return None, str(e)
# ### --- END FIX --- ###


def _save_qc_report_from_dict(
    db: Session, qc_data: Dict[str, Any], job_id: int
) -> Tuple[models.QualityControlReport | None, str | None]:
    rr_number = qc_data.get("rr_number")
    if not rr_number:
        return None, "Missing rr_number"
    if db.query(models.QualityControlReport).filter_by(rr_number=rr_number).first():
        return None, f"QC Report with RR Number {rr_number} already exists."
    try:
        new_qc_report = models.QualityControlReport(
            rr_number=rr_number,
            actual_gcv=qc_data.get("actual_gcv"),
            analysis_data=qc_data.get("analysis_data"),
            file_path=qc_data.get("file_path"),
            raw_data_payload=qc_data,
        )
        db.add(new_qc_report)
        return new_qc_report, None
    except Exception as e:
        return None, str(e)


# --- EXISTING SAVE FUNCTIONS (MODIFIED FOR CONSISTENCY) ---


def _save_po_from_dict(
    db: Session, po_data: Dict[str, Any], job_id: int
) -> Tuple[models.PurchaseOrder | None, str | None]:
    po_number = po_data.get("po_number")
    if not po_number:
        return None, "Missing po_number."
    if db.query(models.PurchaseOrder).filter_by(po_number=str(po_number)).first():
        return None, f"PO {po_number} already exists."
    try:
        prepared_data = prepare_po_data(po_data)
        new_po = models.PurchaseOrder(
            **prepared_data, file_path=po_data.get("file_path")
        )
        db.add(new_po)
        return new_po, None
    except Exception as e:
        db.add(
            models.FailedIngestion(
                job_id=job_id,
                filename=po_data.get("file_path", "structured_file"),
                document_type="PurchaseOrder",
                raw_data=po_data,
                error_message=str(e),
            )
        )
        return None, str(e)


def _save_grn_from_dict(
    db: Session, grn_data: Dict[str, Any], job_id: int
) -> Tuple[models.GoodsReceiptNote | None, str | None]:
    grn_number = grn_data.get("grn_number")
    if not grn_number:
        return None, "Missing grn_number."
    if db.query(models.GoodsReceiptNote).filter_by(grn_number=str(grn_number)).first():
        return None, f"GRN {grn_number} already exists."
    try:
        prepared_data = prepare_grn_data(grn_data)
        new_grn = models.GoodsReceiptNote(
            **prepared_data, file_path=grn_data.get("file_path")
        )
        if prepared_data.get("po_number"):
            po = (
                db.query(models.PurchaseOrder)
                .filter_by(po_number=str(prepared_data["po_number"]))
                .first()
            )
            if po:
                new_grn.po = po
        db.add(new_grn)
        return new_grn, None
    except Exception as e:
        db.add(
            models.FailedIngestion(
                job_id=job_id,
                filename=grn_data.get("file_path", "structured_file"),
                document_type="GoodsReceiptNote",
                raw_data=grn_data,
                error_message=str(e),
            )
        )
        return None, str(e)


def _save_invoice_from_dict(
    db: Session, invoice_data: Dict[str, Any], job_id: int
) -> Tuple[models.Invoice | None, str | None]:
    invoice_id = invoice_data.get("invoice_id")
    if not invoice_id:
        return None, "Missing invoice_id."

    vendor_name = invoice_data.get("vendor_name")
    if (
        vendor_name
        and not db.query(models.VendorSetting)
        .filter_by(vendor_name=vendor_name)
        .first()
    ):
        db.add(models.VendorSetting(vendor_name=vendor_name))

    if db.query(models.Invoice).filter_by(invoice_id=invoice_id).first():
        prepared_data = prepare_invoice_data(invoice_data, job_id)
        prepared_data["invoice_id"] = (
            f"{invoice_id}-DUP-{datetime.utcnow().timestamp()}"
        )
        prepared_data["status"] = models.DocumentStatus.rejected
        trace = [
            {"step": "Ingestion Check", "status": "FAIL", "message": f"Duplicate of invoice '{invoice_id}'."}
        ]
        new_duplicate = models.Invoice(
            **prepared_data, file_path=invoice_data.get("file_path"), match_trace=trace
        )
        db.add(new_duplicate)
        return new_duplicate, "Processed as Duplicate (Rejected)"
    try:
        prepared_data = prepare_invoice_data(invoice_data, job_id)
        new_invoice = models.Invoice(
            **prepared_data, file_path=invoice_data.get("file_path")
        )
        db.add(new_invoice)
        return new_invoice, None
    except Exception as e:
        db.add(
            models.FailedIngestion(
                job_id=job_id,
                filename=invoice_data.get("file_path", "structured_file"),
                document_type="Invoice",
                raw_data=invoice_data,
                error_message=str(e),
            )
        )
        return None, str(e)
