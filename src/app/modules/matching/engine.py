# src/app/modules/matching/engine.py

from sqlalchemy.orm import Session
from sqlalchemy import cast, String
from typing import List, Dict, Any
from datetime import date
import json
import re # <-- ADD IMPORT FOR REGULAR EXPRESSIONS

from app.db import models
from app.utils.auditing import log_audit_event
from app.utils.data_parsing import parse_days_from_string, parse_rate
from app.modules.deduction.calculator import calculate_deductions_for_invoice


def add_trace(trace_list: List, step: str, status: str, message: str, details: Dict = None):
    trace_list.append({"step": step, "status": status, "message": message, "details": details or {}})


def _finalize_invoice_status(invoice: models.Invoice, trace: List, db: Session):
    is_failed = any(t["status"] == "FAIL" for t in trace)
    if is_failed:
        first_failure = next((t for t in trace if t["status"] == "FAIL"), None)
        failure_step = first_failure['step'] if first_failure else ""
        if any(s in failure_step for s in ["Availability", "Master Data Lookup"]):
            invoice.review_category = "missing_document"
        elif any(s in failure_step for s in ["Duplicate", "Future Date", "HSN/SAC"]):
             invoice.review_category = "policy_violation"
        else:
            invoice.review_category = "data_mismatch"
        invoice.status = models.DocumentStatus.needs_review
        add_trace(trace, "Final Result", "FAIL", f"Invoice requires manual review. Category: {invoice.review_category}")
    else:
        invoice.review_category = None
        invoice.status = models.DocumentStatus.matched
        add_trace(trace, "Final Result", "PASS", "All validation checks passed. Proceeding to deduction calculation.")
    invoice.match_trace = trace


def run_match_for_invoice(db: Session, invoice_db_id: int):
    invoice = db.query(models.Invoice).filter(models.Invoice.id == invoice_db_id).first()
    if not invoice: return

    print(f"\n--- Running Full Validation Pipeline for Invoice: {invoice.invoice_id} ---")
    invoice.status = models.DocumentStatus.matching
    db.commit()

    trace: List[Dict[str, Any]] = []
    add_trace(trace, "Initialization", "INFO", f"Starting validation for Invoice {invoice.invoice_id}.")

    try:
        po_numbers_to_find_raw = invoice.related_po_numbers
        po_numbers_to_find = []
        if isinstance(po_numbers_to_find_raw, str):
            cleaned_str = po_numbers_to_find_raw.strip().strip('"')
            try:
                parsed_list = json.loads(cleaned_str)
                if isinstance(parsed_list, list): po_numbers_to_find_raw = parsed_list
            except (json.JSONDecodeError, TypeError):
                 po_numbers_to_find_raw = [cleaned_str]
        if isinstance(po_numbers_to_find_raw, list):
            for item in po_numbers_to_find_raw:
                match = re.search(r'^\d+', str(item))
                if match: po_numbers_to_find.append(match.group(0))

        po = db.query(models.PurchaseOrder).filter(models.PurchaseOrder.po_number.in_(po_numbers_to_find)).first() if po_numbers_to_find else None
        grn = db.query(models.GoodsReceiptNote).filter(cast(models.GoodsReceiptNote.header_data['Bill of Lading'], String) == str(invoice.rr_number)).first() if invoice.rr_number else None
        
        po_vendor_id = po.header_data.get('Vendor') if po else None
        vendor_master = db.query(models.VendorMaster).filter_by(vendor_id=str(po_vendor_id)).first() if po_vendor_id else None
        
        # ### --- DEFINITIVE FIX: Use the new direct link to find the contract --- ###
        contract = db.query(models.Contract).filter_by(vendor_id=vendor_master.id).first() if vendor_master else None
        # ### --- END FIX --- ###

        po_tax_code = po.line_items[0].get('Tax code') if po and po.line_items else None
        po_pmt_terms_code = po.header_data.get('Terms of Payment') if po else None
        po_company_code = po.header_data.get('Company Code') if po else None
        tax_master = db.query(models.TaxCodeMaster).filter_by(tax_code=po_tax_code).first() if po_tax_code else None
        payment_terms_master = db.query(models.PaymentTermsMaster).filter_by(payment_term_code=po_pmt_terms_code).first() if po_pmt_terms_code else None
        company_code_master = db.query(models.CompanyCodeMaster).filter_by(company_code=po_company_code).first() if po_company_code else None
    
    except Exception as e:
        add_trace(trace, "Data Gathering", "FAIL", f"A critical error occurred while fetching linked data: {e}")
        _finalize_invoice_status(invoice, trace, db); db.commit(); return
        
    if not po or not grn or not contract:
        missing = [name for name, doc in [("PO", po), ("GRN", grn), ("Contract", contract)] if not doc]
        add_trace(trace, "Document Availability", "FAIL", f"Missing required linked documents: {', '.join(missing)}.")
        _finalize_invoice_status(invoice, trace, db); db.commit(); return

    add_trace(trace, "Document Availability", "PASS", "All required documents (PO, GRN, Contract) are available.")
    
    if not vendor_master or not tax_master or not payment_terms_master or not company_code_master:
        missing = [name for name, doc in [("Vendor", vendor_master), ("Tax Code", tax_master), ("Payment Term", payment_terms_master), ("Company Code", company_code_master)] if not doc]
        add_trace(trace, "Master Data Lookup", "FAIL", f"Could not find required master data: {', '.join(missing)}.")
        _finalize_invoice_status(invoice, trace, db); db.commit(); return

    add_trace(trace, "Master Data Lookup", "PASS", "All required master data records found.")
    
    inv_qty = parse_rate(invoice.line_items[0].get('quantity')) if invoice.line_items else None
    grn_qty = parse_rate(grn.line_items[0].get('Qty in Un.of Entry')) if grn.line_items else None
    if inv_qty is not None and grn_qty is not None and inv_qty > grn_qty:
        add_trace(trace, "Quantity Mismatch", "FAIL", f"Invoice quantity ({inv_qty}) exceeds GRN received quantity ({grn_qty}).")
    else:
        add_trace(trace, "Quantity Mismatch", "PASS", f"Invoice quantity is within GRN received quantity.")
    
    inv_rate = parse_rate(invoice.rate)
    contract_rate = parse_rate(contract.transportation_rate)
    if inv_rate is not None and contract_rate is not None and abs(inv_rate - contract_rate) > 0.01:
        add_trace(trace, "Price Mismatch", "FAIL", f"Invoice rate ({inv_rate:,.2f}) does not match contract rate ({contract_rate:,.2f}).")
    else:
        add_trace(trace, "Price Mismatch", "PASS", f"Invoice rate matches contract rate.")

    if company_code_master and invoice.billed_to_gstin and invoice.billed_to_gstin != company_code_master.gstin:
        add_trace(trace, "Company Code Mismatch", "FAIL", f"Billed To GSTIN on invoice ({invoice.billed_to_gstin}) does not match the GSTIN for company code {po_company_code} ({company_code_master.gstin}).")
    else:
        add_trace(trace, "Company Code Mismatch", "PASS", "Company code GSTIN matches.")

    if vendor_master and invoice.vendor_gstin and invoice.vendor_gstin != vendor_master.gstin:
        add_trace(trace, "Vendor Mismatch", "FAIL", f"Invoice GSTIN ({invoice.vendor_gstin}) does not match master data GSTIN ({vendor_master.gstin}).")
    else:
        add_trace(trace, "Vendor Mismatch", "PASS", "Vendor GSTIN matches master data.")

    contract_days = parse_days_from_string(contract.payment_terms_description)
    if contract_days is not None and payment_terms_master and contract_days != payment_terms_master.days:
        add_trace(trace, "Payment Terms Discrepancy", "FAIL", f"Contract terms ({contract_days} days) do not match PO terms ({payment_terms_master.days} days).")
    else:
        add_trace(trace, "Payment Terms Discrepancy", "PASS", "Payment terms are consistent.")
            
    invoice_total_tax = (invoice.cgst_rate or 0.0) + (invoice.sgst_rate or 0.0)
    if tax_master and abs(invoice_total_tax - tax_master.total_tax_rate) > 0.01:
        add_trace(trace, "Tax Rate Discrepancy", "FAIL", f"Invoice total tax ({invoice_total_tax}%) does not match PO tax code rate ({tax_master.total_tax_rate}%).")
    else:
        add_trace(trace, "Tax Rate Discrepancy", "PASS", "Tax rates are consistent.")

    if db.query(models.Invoice.id).filter(models.Invoice.id != invoice.id, models.Invoice.invoice_id == invoice.invoice_id, models.Invoice.vendor_name == invoice.vendor_name).first():
        add_trace(trace, "Duplicate Invoice Check", "FAIL", "This appears to be a duplicate of another invoice.")
    else:
        add_trace(trace, "Duplicate Invoice Check", "PASS", "No duplicate invoice found.")

    if invoice.invoice_date and invoice.invoice_date > date.today():
        add_trace(trace, "Future Date Check", "FAIL", f"Invoice date ({invoice.invoice_date}) is in the future.")
    else:
        add_trace(trace, "Future Date Check", "PASS", "Invoice date is valid.")

    if not invoice.hsn_sac_code:
        add_trace(trace, "Missing HSN/SAC Code", "FAIL", "Invoice is missing the HSN/SAC code.")
    else:
        add_trace(trace, "Missing HSN/SAC Code", "PASS", f"HSN/SAC code '{invoice.hsn_sac_code}' is present.")
        
    _finalize_invoice_status(invoice, trace, db)

    if invoice.status == models.DocumentStatus.matched:
        calculate_deductions_for_invoice(db, invoice)

    db.commit()
    print(f"--- ✅ Validation Pipeline Finished for Invoice: {invoice.invoice_id}. Final Status: {invoice.status.value} ---")
