# src/app/modules/deduction/calculator.py

from sqlalchemy.orm import Session
from app.db import models
from app.utils.data_parsing import parse_rate

def calculate_deductions_for_invoice(db: Session, invoice: models.Invoice):
    """
    Calculates quality-based deductions for a fully validated invoice.
    This function is called after all other validation checks pass.
    It modifies the invoice object but does NOT commit the session.
    """
    print(f"🔬 Running Deduction Calculation for Invoice: {invoice.invoice_id}")

    # 1. Fetch linked data required for calculation
    quality_report = db.query(models.QualityControlReport).filter_by(rr_number=invoice.rr_number).first()
    
    # We need the vendor name to find the correct contract
    po = db.query(models.PurchaseOrder).filter(models.PurchaseOrder.po_number.in_(invoice.related_po_numbers)).first()
    if not po:
        # This should not happen if validations passed, but it's a safe guard.
        return
        
    contract = db.query(models.Contract).filter_by(vendor_name=po.vendor_name).first() # Simplified lookup for this plan
    grn = db.query(models.GoodsReceiptNote).filter(models.GoodsReceiptNote.header_data['Bill of Lading'].as_string() == invoice.rr_number).first()

    if not all([quality_report, contract, grn]):
        print(f"  -> ⚠️  Skipping deduction calculation: Missing linked Quality Report, Contract, or GRN for invoice {invoice.invoice_id}.")
        return

    # 2. Gather inputs for calculation
    try:
        actual_gcv = quality_report.actual_gcv
        guaranteed_gcv = contract.guaranteed_gcv
        penalty_logic = contract.penalty_logic or {}
        penalty_threshold_gcv = penalty_logic.get('threshold_gcv')
        penalty_rate_per_cv = penalty_logic.get('rate_per_cv')
        # Assuming the first line item in GRN contains the relevant quantity
        quantity_received = parse_rate(grn.line_items[0].get('Qty in Un.of Entry'))
        
        if not all([actual_gcv, guaranteed_gcv, penalty_threshold_gcv, penalty_rate_per_cv, quantity_received]):
            invoice.deduction_details = {"reasoning": "Missing one or more required values (GCV, Penalty Logic, Quantity) to perform calculation."}
            print(f"  -> ⚠️  Deduction calculation skipped for invoice {invoice.invoice_id} due to missing data.")
            return

    except (KeyError, IndexError, TypeError) as e:
        invoice.deduction_details = {"reasoning": f"Could not perform calculation due to data structure error: {e}"}
        print(f"  -> ❌ Error gathering deduction inputs for invoice {invoice.invoice_id}: {e}")
        return

    # 3. Implement the Deduction Logic Flow
    deduction_amount = 0.0
    reasoning = ""
    result_status = "No penalty applicable."

    if actual_gcv >= guaranteed_gcv:
        reasoning = f"Actual GCV ({actual_gcv}) meets or exceeds the Guaranteed GCV ({guaranteed_gcv})."
        deduction_amount = 0.0
    else: # actual_gcv < guaranteed_gcv
        if actual_gcv >= penalty_threshold_gcv:
            reasoning = f"Actual GCV ({actual_gcv}) is below guarantee ({guaranteed_gcv}) but at or above penalty threshold ({penalty_threshold_gcv}). No deduction as per contract."
            deduction_amount = 0.0
        else: # actual_gcv < penalty_threshold_gcv (Penalty is triggered)
            cv_shortfall = penalty_threshold_gcv - actual_gcv
            deduction_amount = cv_shortfall * penalty_rate_per_cv * quantity_received
            reasoning = f"Actual GCV ({actual_gcv}) is below the penalty threshold ({penalty_threshold_gcv}). Deduction calculated on a pro-rata basis."
            result_status = f"Deduction of {deduction_amount:,.2f} applied."

    # 4. Structure and save the final output to the invoice object
    invoice.deduction_details = {
        "deduction_applied": deduction_amount > 0,
        "deduction_amount": round(deduction_amount, 2),
        "reasoning": reasoning,
        "calculation_details": {
            "source_mine": contract.source_mine,
            "guaranteed_gcv": guaranteed_gcv,
            "actual_gcv": actual_gcv,
            "penalty_threshold_gcv": penalty_threshold_gcv,
            "penalty_rate_per_cv": penalty_rate_per_cv,
            "quantity_tons": quantity_received,
            "result": result_status,
        },
    }
    print(f"  -> ✅ Deduction calculation complete for {invoice.invoice_id}. Amount: {deduction_amount:,.2f}") 