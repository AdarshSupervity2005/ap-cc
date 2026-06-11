# src/app/db/schemas.py
from pydantic import BaseModel, Field
from typing import List, Optional, Any, Dict
from datetime import date, datetime
from app.db.models import DocumentStatus, DocumentTypeEnum

# --- Base Schemas ---


class LineItem(BaseModel):
    description: Optional[str] = None
    quantity: Optional[float] = None
    unit_price: Optional[float] = None
    line_total: Optional[float] = None


class InvoiceBase(BaseModel):
    invoice_id: str
    vendor_name: Optional[str] = None
    related_po_numbers: Optional[List[str]] = []
    invoice_date: Optional[date] = None
    grand_total: Optional[float] = None
    line_items: Optional[List[Dict[str, Any]]] = []
    structured_details: Optional[Dict[str, Any]] = None

    # ### --- NEW FIELDS FOR VALIDATION & DEDUCTION --- ###
    rr_number: Optional[str] = None
    rate: Optional[float] = None
    cgst_rate: Optional[float] = None
    sgst_rate: Optional[float] = None
    deduction_details: Optional[Dict[str, Any]] = None
    # ### --- END NEW FIELDS --- ###


class PurchaseOrderBase(BaseModel):
    po_number: str
    vendor_name: Optional[str] = None
    order_date: Optional[date] = None
    header_data: Optional[Dict[str, Any]] = None
    line_items: Optional[List[Any]] = []


class GoodsReceiptNoteBase(BaseModel):
    grn_number: str
    po_number: Optional[str] = None
    received_date: Optional[date] = None
    header_data: Optional[Dict[str, Any]] = None
    line_items: Optional[List[Any]] = []


# ### --- NEW SCHEMAS FOR CONTRACT, QC, AND MASTER DATA --- ###


class ContractBase(BaseModel):
    contract_id: str
    vendor_name: Optional[str] = None
    source_mine: Optional[str] = None
    guaranteed_gcv: Optional[int] = None
    penalty_logic: Optional[Dict[str, Any]] = None
    payment_terms_description: Optional[str] = None
    transportation_rate: Optional[float] = None
    effective_date: Optional[date] = None


class ContractCreate(ContractBase):
    pass


class Contract(ContractBase):
    id: int
    file_path: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class QualityControlReportBase(BaseModel):
    rr_number: str
    actual_gcv: Optional[int] = None
    analysis_data: Optional[Dict[str, Any]] = None


class QualityControlReportCreate(QualityControlReportBase):
    pass


class QualityControlReport(QualityControlReportBase):
    id: int
    file_path: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class VendorMasterBase(BaseModel):
    vendor_id: str
    vendor_name: str
    gstin: str


class VendorMaster(VendorMasterBase):
    id: int

    class Config:
        from_attributes = True


class TaxCodeMasterBase(BaseModel):
    tax_code: str
    total_tax_rate: float
    cgst_rate: Optional[float] = None
    sgst_rate: Optional[float] = None


class TaxCodeMaster(TaxCodeMasterBase):
    id: int

    class Config:
        from_attributes = True


class PaymentTermsMasterBase(BaseModel):
    payment_term_code: str
    days: int


class PaymentTermsMaster(PaymentTermsMasterBase):
    id: int

    class Config:
        from_attributes = True


class CompanyCodeMasterBase(BaseModel):
    company_code: str
    company_name: Optional[str] = None
    gstin: str


class CompanyCodeMaster(CompanyCodeMasterBase):
    id: int

    class Config:
        from_attributes = True


# ### --- END NEW SCHEMAS --- ###

# --- Job and Audit Log Schemas (No changes) ---


class JobResult(BaseModel):
    filename: str
    status: str
    message: str
    extracted_id: Optional[str] = None
    document_type: Optional[str] = None


class JobBase(BaseModel):
    status: Optional[str] = "processing"
    total_files: Optional[int] = 0
    processed_files: Optional[int] = 0
    summary: Optional[List[JobResult]] = None


class JobCreate(JobBase):
    pass


class Job(JobBase):
    id: int
    created_at: datetime
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class AuditLogBase(BaseModel):
    user: str
    action: str
    summary: Optional[str] = None
    details: Optional[Dict[str, Any]] = None


class AuditLogCreate(AuditLogBase):
    entity_type: str
    entity_id: str
    invoice_db_id: Optional[int] = None


class AuditLog(AuditLogBase):
    id: int
    timestamp: datetime
    entity_type: str
    entity_id: str
    summary: Optional[str] = None

    class Config:
        from_attributes = True


# --- Full Document Schemas ---


class Invoice(InvoiceBase):
    id: int
    status: DocumentStatus

    class Config:
        from_attributes = True


class InvoiceSummary(BaseModel):
    id: int
    invoice_id: str
    vendor_name: Optional[str] = None
    grand_total: Optional[float] = None
    status: DocumentStatus
    invoice_date: Optional[date] = None
    sla_status: Optional[str] = None
    review_category: Optional[str] = None
    hold_until: Optional[datetime] = None

    class Config:
        from_attributes = True


class PurchaseOrder(PurchaseOrderBase):
    id: int

    class Config:
        from_attributes = True


class GoodsReceiptNote(GoodsReceiptNoteBase):
    id: int

    class Config:
        from_attributes = True


# --- User, Auth, and Configuration Schemas (No changes) ---
class RoleBase(BaseModel):
    name: str


class RoleCreate(RoleBase):
    pass


class Role(RoleBase):
    id: int

    class Config:
        from_attributes = True


class PermissionPolicyBase(BaseModel):
    name: str
    conditions: Dict[str, Any]
    is_active: bool = True


class PermissionPolicyCreate(PermissionPolicyBase):
    pass


class PermissionPolicy(PermissionPolicyBase):
    id: int
    user_id: int

    class Config:
        from_attributes = True


class UserBase(BaseModel):
    email: str
    full_name: Optional[str] = None


class UserCreate(UserBase):
    password: str


class User(UserBase):
    id: int
    is_active: bool
    is_approved: bool
    role: Role

    class Config:
        from_attributes = True


class UserWithVendors(User):
    permission_policies: List[PermissionPolicy] = []


class Token(BaseModel):
    access_token: str
    token_type: str


class TokenData(BaseModel):
    email: Optional[str] = None


class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[str] = None
    current_invoice_id: Optional[str] = None
    history: Optional[List[Dict[str, Any]]] = None


class ToolCall(BaseModel):
    name: str
    args: dict


class ChatResponse(BaseModel):
    conversation_id: str
    response_text: str
    tool_calls: Optional[List[ToolCall]] = None


class UpdateInvoiceStatusRequest(BaseModel):
    new_status: DocumentStatus
    reason: Optional[str] = None
    version: int


class FilterCondition(BaseModel):
    field: str
    operator: str
    value: Any


class SearchRequest(BaseModel):
    filters: List[FilterCondition] = Field(default_factory=list)
    search_term: Optional[str] = None
    sort_by: str = "invoice_date"
    sort_order: str = "desc"


class PurchaseOrderUpdateRequest(BaseModel):
    changes: Dict[str, Any]
    version: int


class VendorSettingBase(BaseModel):
    vendor_name: str
    price_tolerance_percent: Optional[float] = None
    quantity_tolerance_percent: Optional[float] = None
    contact_email: Optional[str] = None


class VendorSettingCreate(VendorSettingBase):
    pass


class VendorSettingUpdate(VendorSettingBase):
    id: int


class VendorSetting(VendorSettingBase):
    id: int

    class Config:
        from_attributes = True


class AutomationRuleBase(BaseModel):
    rule_name: str
    vendor_name: Optional[str] = None
    conditions: Dict[str, Any]
    action: str
    is_active: bool = True
    source: str = "user"


class AutomationRuleCreate(AutomationRuleBase):
    pass


class AutomationRule(AutomationRuleBase):
    id: int

    class Config:
        from_attributes = True


class SLABase(BaseModel):
    name: str
    description: Optional[str] = None
    conditions: Dict[str, Any]
    threshold_hours: int
    is_active: bool = True


class SLACreate(SLABase):
    pass


class SLA(SLABase):
    id: int

    class Config:
        from_attributes = True


class CommentBase(BaseModel):
    user: str = "System"
    text: str
    type: str = "internal"


class CommentCreate(CommentBase):
    pass


class Comment(CommentBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


class BatchActionRequest(BaseModel):
    invoice_ids: List[int]


class BatchUpdateStatusRequest(BaseModel):
    invoice_ids: List[int]
    new_status: str
    reason: Optional[str] = None


class LearnedHeuristicBase(BaseModel):
    vendor_name: str
    exception_type: str
    learned_condition: Dict[str, Any]
    resolution_action: str


class LearnedHeuristicCreate(LearnedHeuristicBase):
    pass


class LearnedHeuristic(LearnedHeuristicBase):
    id: int
    trigger_count: int
    confidence_score: float
    last_applied_at: datetime

    class Config:
        from_attributes = True


class LearnedPreferenceBase(BaseModel):
    preference_type: str
    context_key: str
    preference_value: str


class LearnedPreferenceCreate(LearnedPreferenceBase):
    pass


class LearnedPreference(LearnedPreferenceBase):
    id: int
    user_id: int
    created_at: datetime

    class Config:
        from_attributes = True


class UserActionPatternBase(BaseModel):
    pattern_type: str
    entity_name: str
    count: int
    last_detected: datetime


class UserActionPattern(UserActionPatternBase):
    id: int
    user_id: Optional[int] = None

    class Config:
        from_attributes = True


class NotificationBase(BaseModel):
    type: str
    message: str
    related_entity_id: Optional[str] = None
    related_entity_type: Optional[str] = None
    proposed_action: Optional[Dict[str, Any]] = None


class Notification(NotificationBase):
    id: int
    is_read: int
    created_at: datetime

    class Config:
        from_attributes = True


# ### --- NEW SCHEMA FOR DEDUCTION ANALYSIS RESPONSE --- ###

class DeductionAnalysisResponse(BaseModel):
    class ProcessSummary(BaseModel):
        invoice_number: str
        po_number: Optional[str] = None
        grn_number: Optional[str] = None
        vendor_name: Optional[str] = None
        invoice_value: Optional[float] = None
        final_payable_amount: Optional[float] = None
        status: str

    class ValidationResult(BaseModel):
        check: str
        status: str
        details: str

    class DeductionCalculation(BaseModel):
        class CalculationDetails(BaseModel):
            source_mine: Optional[str] = None
            guaranteed_gcv: Optional[int] = None
            actual_gcv: Optional[int] = None
            penalty_threshold_gcv: Optional[int] = None
            penalty_rate: Optional[float] = None
            result: str

        deduction_applied: bool
        deduction_amount: float
        reasoning: str
        calculation_details: CalculationDetails

    process_summary: ProcessSummary
    validation_results: List[Dict[str, Any]]  # Reusing dict for flexibility from match_trace
    deduction_calculation: Optional[DeductionCalculation] = None

# ### --- END NEW SCHEMA --- ###
