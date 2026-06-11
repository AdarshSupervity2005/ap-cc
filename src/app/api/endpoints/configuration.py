# src/app/api/endpoints/configuration.py
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, cast, Float, case
from typing import List, Optional
from pydantic import BaseModel

from app.api.dependencies import get_db, get_current_active_admin
from app.db import models, schemas
from app.db.session import engine  # Import the engine for dialect detection

# --- ADDED: Import the audit logger ---
from app.utils.auditing import log_audit_event

router = APIRouter()


# --- SIMPLE HEALTH CHECK ENDPOINT ---
@router.get("/health", summary="Configuration Health Check")
def get_config_health():
    """
    Simple health check endpoint for the configuration service.
    Returns basic app status without requiring database access.
    """
    return {"status": "healthy", "service": "configuration"}


# --- HELPER FUNCTION FOR DIALECT-SPECIFIC DATE DIFFERENCE ---
def _get_date_diff_days(date_col_1, date_col_2):
    """
    Returns a SQLAlchemy expression for the difference between two dates in days,
    handling different database dialects.
    """
    dialect = engine.dialect.name
    if dialect == "postgresql":
        # For PostgreSQL, simple subtraction gives days
        return date_col_1 - date_col_2
    else:  # Default to SQLite
        # For SQLite, use julianday
        return func.julianday(date_col_1) - func.julianday(date_col_2)


# --- NEW SCHEMA for Vendor Performance ---
class VendorPerformanceSummary(schemas.VendorSetting):
    total_invoices: int
    exception_rate: float
    avg_payment_time_days: Optional[float]


# --- NEW ENDPOINT for Vendor Performance ---
@router.get(
    "/vendor-performance-summary", response_model=List[VendorPerformanceSummary]
)
def get_vendor_performance_summary(
    db: Session = Depends(get_db),
    admin_user: models.User = Depends(get_current_active_admin),
):
    """
    Retrieves all vendor settings and enriches them with performance KPIs. Admin only.
    """
    settings = db.query(models.VendorSetting).all()
    vendor_names = [s.vendor_name for s in settings]

    # Pre-calculate stats for all vendors with settings
    invoice_stats = (
        db.query(
            models.Invoice.vendor_name,
            func.count(models.Invoice.id).label("total_invoices"),
            (
                cast(
                    func.sum(
                        case(
                            (
                                models.Invoice.status
                                == models.DocumentStatus.needs_review,
                                1,
                            ),
                            else_=0,
                        )
                    ),
                    Float,
                )
                / cast(func.count(models.Invoice.id), Float)
                * 100
            ).label("exception_rate"),
            func.avg(
                _get_date_diff_days(
                    models.Invoice.paid_date, models.Invoice.invoice_date
                )
            ).label("avg_payment_days"),
        )
        .filter(models.Invoice.vendor_name.in_(vendor_names))
        .group_by(models.Invoice.vendor_name)
        .all()
    )

    stats_map = {row.vendor_name: row for row in invoice_stats}

    results = []
    for setting in settings:
        stats = stats_map.get(setting.vendor_name)
        summary = VendorPerformanceSummary(
            **setting.__dict__,
            total_invoices=stats.total_invoices if stats else 0,
            exception_rate=(
                round(stats.exception_rate, 1)
                if stats and stats.exception_rate is not None
                else 0.0
            ),
            avg_payment_time_days=(
                round(stats.avg_payment_days, 1)
                if stats and stats.avg_payment_days is not None
                else None
            ),
        )
        results.append(summary)

    return sorted(results, key=lambda x: x.exception_rate, reverse=True)


# --- Vendor Settings Endpoints (Full CRUD) ---
@router.get("/vendor-settings", response_model=List[schemas.VendorSetting])
def get_all_vendor_settings(
    db: Session = Depends(get_db),
    admin_user: models.User = Depends(get_current_active_admin),
):
    """Retrieves all vendor-specific settings. Admin only."""
    return (
        db.query(models.VendorSetting).order_by(models.VendorSetting.vendor_name).all()
    )


@router.post(
    "/vendor-settings",
    response_model=schemas.VendorSetting,
    status_code=status.HTTP_201_CREATED,
)
def create_vendor_setting(
    setting_data: schemas.VendorSettingCreate,
    db: Session = Depends(get_db),
    admin_user: models.User = Depends(get_current_active_admin),
):
    """Creates a new vendor-specific setting. Admin only."""
    new_setting = models.VendorSetting(**setting_data.model_dump())
    db.add(new_setting)

    # --- ADDED: Audit logging ---
    log_audit_event(
        db=db,
        user=admin_user.email,
        action="Vendor Setting Created",
        entity_type="VendorSetting",
        entity_id=new_setting.vendor_name,
        summary=f"Created settings for {new_setting.vendor_name}",
        details=setting_data.model_dump(),
    )
    # --- END ADDED ---

    db.commit()
    db.refresh(new_setting)
    return new_setting


@router.put("/vendor-settings/{setting_id}", response_model=schemas.VendorSetting)
def update_single_vendor_setting(
    setting_id: int,
    setting_data: schemas.VendorSettingCreate,
    db: Session = Depends(get_db),
    admin_user: models.User = Depends(get_current_active_admin),
):
    """Updates a single vendor setting. Admin only."""
    setting = (
        db.query(models.VendorSetting)
        .filter(models.VendorSetting.id == setting_id)
        .first()
    )
    if not setting:
        raise HTTPException(status_code=404, detail="Vendor setting not found")
    update_data = setting_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(setting, key, value)

    # --- ADDED: Audit logging ---
    log_audit_event(
        db=db,
        user=admin_user.email,
        action="Vendor Setting Updated",
        entity_type="VendorSetting",
        entity_id=setting.vendor_name,
        summary=f"Updated settings for {setting.vendor_name}",
        details={"changes": update_data},
    )
    # --- END ADDED ---

    db.commit()
    db.refresh(setting)
    return setting


@router.delete("/vendor-settings/{setting_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_vendor_setting(
    setting_id: int,
    db: Session = Depends(get_db),
    admin_user: models.User = Depends(get_current_active_admin),
):
    """Deletes a vendor setting. Admin only."""
    setting = (
        db.query(models.VendorSetting)
        .filter(models.VendorSetting.id == setting_id)
        .first()
    )
    if not setting:
        raise HTTPException(status_code=404, detail="Vendor setting not found")

    vendor_name = setting.vendor_name  # Capture before delete
    db.delete(setting)

    # --- ADDED: Audit logging ---
    log_audit_event(
        db=db,
        user=admin_user.email,
        action="Vendor Setting Deleted",
        entity_type="VendorSetting",
        entity_id=vendor_name,
        summary=f"Deleted settings for {vendor_name}",
    )
    # --- END ADDED ---

    db.commit()
    return


# --- Automation Rules Endpoints (Full CRUD) ---
@router.get("/automation-rules", response_model=List[schemas.AutomationRule])
def get_all_automation_rules(
    db: Session = Depends(get_db),
    admin_user: models.User = Depends(get_current_active_admin),
):
    """Retrieves all automation rules. Admin only."""
    return db.query(models.AutomationRule).order_by(models.AutomationRule.id).all()


@router.post(
    "/automation-rules",
    response_model=schemas.AutomationRule,
    status_code=status.HTTP_201_CREATED,
)
def create_new_automation_rule(
    rule_data: schemas.AutomationRuleCreate,
    db: Session = Depends(get_db),
    admin_user: models.User = Depends(get_current_active_admin),
):
    """Creates a new automation rule. Admin only."""
    new_rule = models.AutomationRule(**rule_data.model_dump())
    db.add(new_rule)

    # --- ADDED: Audit logging ---
    log_audit_event(
        db=db,
        user=admin_user.email,
        action="Automation Rule Created",
        entity_type="AutomationRule",
        entity_id=new_rule.rule_name,
        summary=f"Created rule: '{new_rule.rule_name}'",
        details=rule_data.model_dump(),
    )
    # --- END ADDED ---

    db.commit()
    db.refresh(new_rule)
    return new_rule


@router.put("/automation-rules/{rule_id}", response_model=schemas.AutomationRule)
def update_automation_rule(
    rule_id: int,
    rule_data: schemas.AutomationRuleCreate,
    db: Session = Depends(get_db),
    admin_user: models.User = Depends(get_current_active_admin),
):
    """Updates an automation rule. Admin only."""
    rule = (
        db.query(models.AutomationRule)
        .filter(models.AutomationRule.id == rule_id)
        .first()
    )
    if not rule:
        raise HTTPException(status_code=404, detail="Automation rule not found")

    update_data = rule_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(rule, key, value)

    # --- ADDED: Audit logging ---
    log_audit_event(
        db=db,
        user=admin_user.email,
        action="Automation Rule Updated",
        entity_type="AutomationRule",
        entity_id=rule.rule_name,
        summary=f"Updated rule: '{rule.rule_name}'",
        details={"changes": update_data},
    )
    # --- END ADDED ---

    db.commit()
    db.refresh(rule)
    return rule


@router.delete("/automation-rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_automation_rule(
    rule_id: int,
    db: Session = Depends(get_db),
    admin_user: models.User = Depends(get_current_active_admin),
):
    """Deletes an automation rule. Admin only."""
    rule = (
        db.query(models.AutomationRule)
        .filter(models.AutomationRule.id == rule_id)
        .first()
    )
    if not rule:
        raise HTTPException(status_code=404, detail="Automation rule not found")

    rule_name = rule.rule_name  # Capture before delete
    db.delete(rule)

    # --- ADDED: Audit logging ---
    log_audit_event(
        db=db,
        user=admin_user.email,
        action="Automation Rule Deleted",
        entity_type="AutomationRule",
        entity_id=rule_name,
        summary=f"Deleted rule: '{rule_name}'",
    )
    # --- END ADDED ---

    db.commit()
    return


# --- Extraction Field Configuration Endpoints ---


class ExtractionFieldConfigUpdate(BaseModel):
    id: int
    is_enabled: bool


class ExtractionFieldConfigResponse(BaseModel):
    id: int
    document_type: models.DocumentTypeEnum
    field_name: str
    display_name: str
    is_enabled: bool
    is_essential: bool
    is_editable: bool

    class Config:
        from_attributes = True


@router.get("/extraction-fields", response_model=List[ExtractionFieldConfigResponse])
def get_extraction_field_configurations(
    db: Session = Depends(get_db),
    admin_user: models.User = Depends(get_current_active_admin),
):
    """
    Retrieves all configurable extraction fields for all document types. Admin only.
    """
    configs = (
        db.query(models.ExtractionFieldConfiguration)
        .order_by(
            models.ExtractionFieldConfiguration.document_type,
            models.ExtractionFieldConfiguration.id,
        )
        .all()
    )
    return configs


@router.put("/extraction-fields", response_model=List[ExtractionFieldConfigResponse])
def update_extraction_field_configurations(
    updates: List[ExtractionFieldConfigUpdate],
    db: Session = Depends(get_db),
    admin_user: models.User = Depends(get_current_active_admin),
):
    """
    Bulk updates the 'is_enabled' status for a list of field configurations. Admin only.
    """
    updated_ids = [u.id for u in updates]
    configs = (
        db.query(models.ExtractionFieldConfiguration)
        .filter(models.ExtractionFieldConfiguration.id.in_(updated_ids))
        .all()
    )

    config_map = {c.id: c for c in configs}

    for update in updates:
        config_to_update = config_map.get(update.id)
        if config_to_update:
            # Prevent disabling essential fields
            if not config_to_update.is_essential:
                config_to_update.is_enabled = update.is_enabled

    db.commit()

    # Return the updated state of the requested configs
    return [config_map[uid] for uid in updated_ids if uid in config_map]


@router.get("/all-vendor-names", response_model=List[str])
def get_all_vendor_names(db: Session = Depends(get_db)):
    """
    Retrieves a list of all unique vendor names from the vendor settings.
    """
    vendor_names = (
        db.query(models.VendorSetting.vendor_name)
        .distinct()
        .order_by(models.VendorSetting.vendor_name)
        .all()
    )
    return [name for (name,) in vendor_names]


# --- SLA Endpoints (Full CRUD) ---


@router.get("/slas", response_model=List[schemas.SLA])
def get_all_slas(
    db: Session = Depends(get_db),
    admin_user: models.User = Depends(get_current_active_admin),
):
    """Retrieves all SLA policies. Admin only."""
    return db.query(models.SLA).order_by(models.SLA.id).all()


@router.post("/slas", response_model=schemas.SLA, status_code=status.HTTP_201_CREATED)
def create_sla(
    sla_data: schemas.SLACreate,
    db: Session = Depends(get_db),
    admin_user: models.User = Depends(get_current_active_admin),
):
    """Creates a new SLA policy. Admin only."""
    new_sla = models.SLA(**sla_data.model_dump())
    db.add(new_sla)

    # --- ADDED: Audit logging ---
    log_audit_event(
        db=db,
        user=admin_user.email,
        action="SLA Created",
        entity_type="SLA",
        entity_id=new_sla.name,
        summary=f"Created SLA: '{new_sla.name}'",
        details=sla_data.model_dump(),
    )
    # --- END ADDED ---

    db.commit()
    db.refresh(new_sla)
    return new_sla


@router.put("/slas/{sla_id}", response_model=schemas.SLA)
def update_sla(
    sla_id: int,
    sla_data: schemas.SLACreate,
    db: Session = Depends(get_db),
    admin_user: models.User = Depends(get_current_active_admin),
):
    """Updates an SLA policy. Admin only."""
    sla = db.query(models.SLA).filter(models.SLA.id == sla_id).first()
    if not sla:
        raise HTTPException(status_code=404, detail="SLA not found")

    update_data = sla_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(sla, key, value)

    # --- ADDED: Audit logging ---
    log_audit_event(
        db=db,
        user=admin_user.email,
        action="SLA Updated",
        entity_type="SLA",
        entity_id=sla.name,
        summary=f"Updated SLA: '{sla.name}'",
        details={"changes": update_data},
    )
    # --- END ADDED ---

    db.commit()
    db.refresh(sla)
    return sla


@router.delete("/slas/{sla_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_sla(
    sla_id: int,
    db: Session = Depends(get_db),
    admin_user: models.User = Depends(get_current_active_admin),
):
    """Deletes an SLA policy. Admin only."""
    sla = db.query(models.SLA).filter(models.SLA.id == sla_id).first()
    if not sla:
        raise HTTPException(status_code=404, detail="SLA not found")

    sla_name = sla.name  # Capture before delete
    db.delete(sla)

    # --- ADDED: Audit logging ---
    log_audit_event(
        db=db,
        user=admin_user.email,
        action="SLA Deleted",
        entity_type="SLA",
        entity_id=sla_name,
        summary=f"Deleted SLA: '{sla_name}'",
    )
    # --- END ADDED ---

    db.commit()
    return
