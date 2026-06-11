# src/app/db/models.py
import enum
from datetime import datetime
from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    Date,
    JSON,
    Enum,
    ForeignKey,
    DateTime,
    func,
    Boolean,
    Table,
    Text,
)
from sqlalchemy.orm import relationship, declarative_base

Base = declarative_base()

# --- User, Role, and Permission Models (No changes) ---


class Role(Base):
    __tablename__ = "roles"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True)
    users = relationship("User", back_populates="role")


class PermissionPolicy(Base):
    __tablename__ = "permission_policies"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False, default="Default Policy")
    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    conditions = Column(JSON, nullable=False)
    is_active = Column(Boolean, default=True)


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    full_name = Column(String, nullable=True)
    is_active = Column(Boolean, default=True)
    is_approved = Column(Boolean, default=False)
    role_id = Column(Integer, ForeignKey("roles.id"))
    role = relationship("Role", back_populates="users")
    permission_policies = relationship("PermissionPolicy", cascade="all, delete-orphan")


# --- Association Tables (No changes) ---


class InvoicePurchaseOrderAssociation(Base):
    __tablename__ = "invoice_po_association"
    invoice_id = Column(
        Integer, ForeignKey("invoices.id", ondelete="CASCADE"), primary_key=True
    )
    po_id = Column(
        Integer, ForeignKey("purchase_orders.id", ondelete="CASCADE"), primary_key=True
    )


class InvoiceGRNAssociation(Base):
    __tablename__ = "invoice_grn_association"
    invoice_id = Column(
        Integer, ForeignKey("invoices.id", ondelete="CASCADE"), primary_key=True
    )
    grn_id = Column(
        Integer,
        ForeignKey("goods_receipt_notes.id", ondelete="CASCADE"),
        primary_key=True,
    )


# --- Document Status Enum (No changes) ---
class DocumentStatus(str, enum.Enum):
    ingested = "ingested"
    matching = "matching"
    needs_review = "needs_review"
    pending_vendor_response = "pending_vendor_response"
    pending_internal_response = "pending_internal_response"
    on_hold = "on_hold"
    matched = "matched"
    qa_approval = "qa_approval"
    pending_payment = "pending_payment"
    paid = "paid"
    rejected = "rejected"


# --- Document Type Enum (No changes) ---
class DocumentTypeEnum(str, enum.Enum):
    Invoice = "Invoice"
    PurchaseOrder = "PurchaseOrder"
    GoodsReceiptNote = "GoodsReceiptNote"
    Contract = "Contract"
    QualityControlReport = "QualityControlReport"


# --- Core Data Models (UPGRADED AND NEW) ---


class Job(Base):
    __tablename__ = "jobs"
    id = Column(Integer, primary_key=True, index=True)
    status = Column(String, default="processing")
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    total_files = Column(Integer, default=0)
    processed_files = Column(Integer, default=0)
    summary = Column(JSON, nullable=True)


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"
    id = Column(Integer, primary_key=True, index=True)
    po_number = Column(String, unique=True, index=True, nullable=False)
    header_data = Column(JSON, nullable=True)
    line_items = Column(JSON, nullable=True)
    vendor_name = Column(String, index=True)
    order_date = Column(Date, nullable=True)
    grand_total = Column(Float, nullable=True)
    source_type = Column(String, default="csv_import")
    raw_data_payload = Column(JSON, nullable=True)
    file_path = Column(String, nullable=True)
    version = Column(Integer, nullable=False, default=1, server_default="1")
    __mapper_args__ = {"version_id_col": version, "version_id_generator": False}
    invoices = relationship(
        "Invoice", secondary="invoice_po_association", back_populates="purchase_orders"
    )
    grns = relationship("GoodsReceiptNote", back_populates="po")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class GoodsReceiptNote(Base):
    __tablename__ = "goods_receipt_notes"
    id = Column(Integer, primary_key=True, index=True)
    grn_number = Column(String, unique=True, index=True, nullable=False)
    header_data = Column(JSON, nullable=True)
    line_items = Column(JSON, nullable=True)
    po_number = Column(
        String, ForeignKey("purchase_orders.po_number"), nullable=True, index=True
    )
    received_date = Column(Date, nullable=True)
    source_type = Column(String, default="csv_import")
    raw_data_payload = Column(JSON, nullable=True)
    file_path = Column(String, nullable=True)
    po = relationship("PurchaseOrder", back_populates="grns")
    invoices = relationship(
        "Invoice", secondary="invoice_grn_association", back_populates="grns"
    )
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Invoice(Base):
    __tablename__ = "invoices"
    id = Column(Integer, primary_key=True, index=True)
    invoice_id = Column(String, unique=True, index=True, nullable=False)
    vendor_name = Column(String, index=True)
    invoice_date = Column(Date, nullable=True)
    due_date = Column(Date, nullable=True)
    grand_total = Column(Float, nullable=True)
    subtotal = Column(Float, nullable=True)
    tax = Column(Float, nullable=True)
    structured_details = Column(JSON, nullable=True)
    line_items = Column(JSON, nullable=True)
    related_po_numbers = Column(JSON, nullable=True, default=list)
    related_grn_numbers = Column(JSON, nullable=True, default=list)
    status = Column(
        Enum(DocumentStatus),
        default=DocumentStatus.ingested,
        nullable=False,
        index=True,
    )
    review_category = Column(String, nullable=True, index=True)
    match_trace = Column(JSON, nullable=True)
    notes = Column(String, nullable=True)
    gl_code = Column(String, nullable=True)
    paid_date = Column(Date, nullable=True)
    hold_until = Column(DateTime, nullable=True)
    file_path = Column(String, nullable=True)
    job_id = Column(Integer, ForeignKey("jobs.id"), nullable=True)
    version = Column(Integer, nullable=False, default=1, server_default="1")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # ### --- NEW FIELDS FOR VALIDATION & DEDUCTION --- ###
    rr_number = Column(String, index=True, nullable=True)
    vendor_gstin = Column(String, nullable=True)
    billed_to_gstin = Column(String, nullable=True)
    hsn_sac_code = Column(String, nullable=True)
    rate = Column(Float, nullable=True)
    cgst_rate = Column(Float, nullable=True)
    sgst_rate = Column(Float, nullable=True)
    deduction_details = Column(JSON, nullable=True)
    # ### --- END NEW FIELDS --- ###

    __mapper_args__ = {"version_id_col": version, "version_id_generator": False}

    job = relationship("Job")
    purchase_orders = relationship(
        "PurchaseOrder", secondary="invoice_po_association", back_populates="invoices"
    )
    grns = relationship(
        "GoodsReceiptNote",
        secondary="invoice_grn_association",
        back_populates="invoices",
    )
    comments = relationship(
        "Comment", back_populates="invoice", cascade="all, delete-orphan"
    )
    audit_logs = relationship(
        "AuditLog", back_populates="invoice", cascade="all, delete-orphan"
    )


# ### --- NEW MODELS FOR CONTRACTS, QC, and MASTER DATA --- ###


class Contract(Base):
    __tablename__ = "contracts"
    id = Column(Integer, primary_key=True, index=True)
    contract_id = Column(String, unique=True, index=True)
    
    # ### --- MODIFICATION: Add direct link to VendorMaster --- ###
    vendor_id = Column(Integer, ForeignKey("vendor_master.id"), nullable=True, index=True)
    vendor = relationship("VendorMaster")
    # ### --- END MODIFICATION --- ###
    
    vendor_name = Column(String, index=True, nullable=True)
    source_mine = Column(String, nullable=True)
    guaranteed_gcv = Column(Integer, nullable=True)
    penalty_logic = Column(JSON, nullable=True)
    payment_terms_description = Column(String, nullable=True)
    transportation_rate = Column(Float, nullable=True)
    effective_date = Column(Date, nullable=True)
    end_date = Column(Date, nullable=True)
    subject = Column(String, nullable=True)
    summary = Column(Text, nullable=True)
    file_path = Column(String, nullable=True)
    raw_data_payload = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class QualityControlReport(Base):
    __tablename__ = "quality_control_reports"
    id = Column(Integer, primary_key=True, index=True)
    rr_number = Column(String, unique=True, index=True, nullable=False)
    actual_gcv = Column(Integer, nullable=True)
    analysis_data = Column(JSON, nullable=True)
    file_path = Column(String, nullable=True)
    raw_data_payload = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class VendorMaster(Base):
    __tablename__ = "vendor_master"
    id = Column(Integer, primary_key=True, index=True)
    vendor_id = Column(String, unique=True, index=True, nullable=False)
    vendor_name = Column(String, nullable=False)
    gstin = Column(String, unique=True, nullable=False)


class TaxCodeMaster(Base):
    __tablename__ = "tax_code_master"
    id = Column(Integer, primary_key=True, index=True)
    tax_code = Column(String, unique=True, nullable=False)
    total_tax_rate = Column(Float, nullable=False)
    cgst_rate = Column(Float, nullable=True)
    sgst_rate = Column(Float, nullable=True)


class PaymentTermsMaster(Base):
    __tablename__ = "payment_terms_master"
    id = Column(Integer, primary_key=True, index=True)
    payment_term_code = Column(String, unique=True, nullable=False)
    days = Column(Integer, nullable=False)


class CompanyCodeMaster(Base):
    __tablename__ = "company_code_master"
    id = Column(Integer, primary_key=True, index=True)
    company_code = Column(String, unique=True, index=True, nullable=False)
    company_name = Column(String, nullable=True)
    gstin = Column(String, unique=True, nullable=False)


# ### --- END NEW MODELS --- ###

# --- Supporting Models (No changes) ---


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow)
    user = Column(String, default="System")
    entity_type = Column(String, index=True)
    entity_id = Column(String, index=True)
    action = Column(String)
    summary = Column(String, nullable=True)
    details = Column(JSON, nullable=True)
    invoice_db_id = Column(
        Integer,
        ForeignKey("invoices.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    invoice = relationship("Invoice", back_populates="audit_logs")


class VendorSetting(Base):
    __tablename__ = "vendor_settings"
    id = Column(Integer, primary_key=True, index=True)
    vendor_name = Column(String, unique=True, index=True, nullable=False)
    price_tolerance_percent = Column(Float, nullable=True)
    quantity_tolerance_percent = Column(Float, nullable=True)
    contact_email = Column(String, nullable=True)
    bank_details = Column(JSON, nullable=True)


class LearnedHeuristic(Base):
    __tablename__ = "learned_heuristics"
    id = Column(Integer, primary_key=True, index=True)
    vendor_name = Column(String, index=True, nullable=False)
    exception_type = Column(String, index=True, nullable=False)
    learned_condition = Column(JSON, nullable=False)
    resolution_action = Column(String, nullable=False)
    trigger_count = Column(Integer, default=1)
    confidence_score = Column(Float, default=0.1)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_applied_at = Column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )
    is_dismissed = Column(Boolean, default=False, nullable=False)


class Notification(Base):
    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True, index=True)
    type = Column(String, index=True, nullable=False)
    message = Column(String, nullable=False)
    related_entity_id = Column(String, nullable=True)
    related_entity_type = Column(String, nullable=True)
    proposed_action = Column(JSON, nullable=True)
    is_read = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)


class AutomationRule(Base):
    __tablename__ = "automation_rules"
    id = Column(Integer, primary_key=True, index=True)
    rule_name = Column(String, nullable=False)
    source = Column(String, default="user")
    vendor_name = Column(String, index=True, nullable=True)
    conditions = Column(JSON, nullable=False)
    action = Column(String, nullable=False)
    is_active = Column(Integer, default=1)


class SLA(Base):
    __tablename__ = "slas"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    description = Column(String, nullable=True)
    conditions = Column(JSON, nullable=False)
    threshold_hours = Column(Integer, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)


class UserActionPattern(Base):
    __tablename__ = "user_action_patterns"
    id = Column(Integer, primary_key=True, index=True)
    pattern_type = Column(String, index=True, nullable=False)
    entity_name = Column(String, index=True, nullable=False)
    count = Column(Integer, default=1, nullable=False)
    last_detected = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    user = relationship("User")


class LearnedPreference(Base):
    __tablename__ = "learned_preferences"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    preference_type = Column(String, index=True, nullable=False)
    context_key = Column(String, index=True, nullable=False)
    preference_value = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    user = relationship("User")


class FailedIngestion(Base):
    __tablename__ = "failed_ingestions"
    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id"), nullable=False)
    filename = Column(String, nullable=False)
    document_type = Column(String, nullable=False)
    raw_data = Column(JSON, nullable=False)
    error_message = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    job = relationship("Job")


class ExtractionFieldConfiguration(Base):
    __tablename__ = "extraction_field_configurations"
    id = Column(Integer, primary_key=True, index=True)
    document_type = Column(Enum(DocumentTypeEnum), nullable=False, index=True)
    field_name = Column(String, nullable=False)
    display_name = Column(String, nullable=False)
    is_enabled = Column(Boolean, default=True, nullable=False)
    is_editable = Column(Boolean, default=False, nullable=False)
    is_essential = Column(Boolean, default=False, nullable=False)


class Comment(Base):
    __tablename__ = "comments"
    id = Column(Integer, primary_key=True, index=True)
    invoice_id = Column(
        Integer, ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False
    )
    user = Column(String, default="System")
    text = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    type = Column(String, default="internal")
    invoice = relationship("Invoice", back_populates="comments")
