# src/app/services/rule_evaluator.py
from datetime import datetime, timedelta, date
from app.db.models import Invoice


def evaluate_condition(invoice: Invoice, condition: dict) -> bool:
    """Evaluates a single condition against an invoice."""
    field = condition.get("field")
    operator = condition.get("operator")
    value = condition.get("value")

    if not all([field, operator]):
        return False

    invoice_value = getattr(invoice, field, None)

    # Handle specific operators
    try:
        if operator == "is_null":
            return invoice_value is None
        if invoice_value is None:
            return False  # For all other operators, if the invoice value is null, it's a fail.

        if operator == "equals":
            return str(invoice_value).lower() == str(value).lower()
        if operator == "not_equals":
            return str(invoice_value).lower() != str(value).lower()
        if operator == "contains":
            return str(value).lower() in str(invoice_value).lower()
        if operator == ">":
            return float(invoice_value) > float(value)
        if operator == "<":
            return float(invoice_value) < float(value)
        if operator == ">=":
            return float(invoice_value) >= float(value)
        if operator == "<=":
            return float(invoice_value) <= float(value)
        if operator == "is_within_next_days":
            if isinstance(invoice_value, (datetime, date)):
                future_date = datetime.now() + timedelta(days=int(value))
                return invoice_value <= future_date.date()
    except (ValueError, TypeError):
        return False

    return False


def evaluate_policy(invoice: Invoice, policy: dict) -> bool:
    """
    Evaluates a full policy (with logical operators) against an invoice.
    """
    conditions = policy.get("conditions", [])
    if not conditions:
        return False  # A policy must have conditions to be valid.

    logical_operator = policy.get("logical_operator", "AND").upper()

    if logical_operator == "AND":
        # For AND, all conditions must be true.
        return all(evaluate_condition(invoice, cond) for cond in conditions)
    elif logical_operator == "OR":
        # For OR, at least one condition must be true.
        return any(evaluate_condition(invoice, cond) for cond in conditions)

    return False
