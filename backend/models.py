"""Pydantic models shared across routers."""
from datetime import datetime, date
from typing import List, Optional, Any, Dict
from pydantic import BaseModel, Field, EmailStr, ConfigDict
import uuid


def _uid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.utcnow()


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------
class UserCreate(BaseModel):
    name: str
    email: EmailStr
    password: str
    role: str = Field(default="staff", description="admin|manager|staff")
    assigned_company_ids: List[str] = []
    monthly_salary: Optional[float] = 0
    working_days_per_month: Optional[int] = 26


class UserUpdate(BaseModel):
    name: Optional[str] = None
    role: Optional[str] = None
    active: Optional[bool] = None
    assigned_company_ids: Optional[List[str]] = None
    monthly_salary: Optional[float] = None
    working_days_per_month: Optional[int] = None


class PasswordChange(BaseModel):
    new_password: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    name: str
    email: str
    role: str
    active: bool = True
    assigned_company_ids: List[str] = []
    monthly_salary: Optional[float] = 0
    working_days_per_month: Optional[int] = 26
    created_at: Optional[str] = None


# ---------------------------------------------------------------------------
# Transfer requests (admin-approved company reassignment)
# ---------------------------------------------------------------------------
class TransferRequestCreate(BaseModel):
    company_id: str
    to_user_id: str
    reason: Optional[str] = None


class TransferRequestDecision(BaseModel):
    note: Optional[str] = None


# ---------------------------------------------------------------------------
# Companies
# ---------------------------------------------------------------------------
class DirectorContact(BaseModel):
    name: str
    email: EmailStr
    role: str = "Director"


class CompanyCreate(BaseModel):
    name: str
    industry: Optional[str] = None
    address: Optional[str] = None
    gst: Optional[str] = None
    pan: Optional[str] = None
    directors: List[DirectorContact] = []
    default_cc_emails: List[EmailStr] = []
    logo_url: Optional[str] = None
    notes: Optional[str] = None


class CompanyUpdate(BaseModel):
    name: Optional[str] = None
    industry: Optional[str] = None
    address: Optional[str] = None
    gst: Optional[str] = None
    pan: Optional[str] = None
    directors: Optional[List[DirectorContact]] = None
    default_cc_emails: Optional[List[EmailStr]] = None
    logo_url: Optional[str] = None
    notes: Optional[str] = None


# ---------------------------------------------------------------------------
# Candidates & Recruitment
# ---------------------------------------------------------------------------
STAGES = ["sourced", "screening", "interview", "offer", "hired", "rejected"]
PRIORITIES = ["p0", "p1", "p2"]
NEXT_ACTIONS = ["call", "interview", "email", "document", "other"]


class CandidateCreate(BaseModel):
    company_id: str
    name: str
    email: EmailStr
    phone: Optional[str] = None
    role_applied: str
    source: Optional[str] = None
    stage: str = "sourced"
    priority: str = "p2"
    next_action: Optional[str] = "call"
    next_followup_date: Optional[str] = None
    resume_url: Optional[str] = None
    resume_text: Optional[str] = None
    notes: Optional[str] = None
    assigned_to: Optional[str] = None
    expected_ctc: Optional[float] = None
    current_ctc: Optional[float] = None
    experience_years: Optional[float] = None
    job_position_id: Optional[str] = None


class CandidateUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    role_applied: Optional[str] = None
    source: Optional[str] = None
    stage: Optional[str] = None
    priority: Optional[str] = None
    next_action: Optional[str] = None
    next_followup_date: Optional[str] = None
    resume_url: Optional[str] = None
    resume_text: Optional[str] = None
    notes: Optional[str] = None
    assigned_to: Optional[str] = None
    expected_ctc: Optional[float] = None
    current_ctc: Optional[float] = None
    experience_years: Optional[float] = None
    job_position_id: Optional[str] = None
    manual_rating: Optional[float] = None
    manual_rating_note: Optional[str] = None


class TimelineEventCreate(BaseModel):
    kind: str = Field(description="call|interview|email|note|stage_change|document|other")
    title: str
    detail: Optional[str] = None


# ---------------------------------------------------------------------------
# Onboarding
# ---------------------------------------------------------------------------
class ChecklistItemInput(BaseModel):
    id: Optional[str] = None
    label: str
    completed: bool = False
    note: Optional[str] = None


class OnboardingCreate(BaseModel):
    candidate_id: Optional[str] = None
    company_id: str
    name: str
    email: EmailStr
    role: str
    start_date: Optional[str] = None
    next_followup_date: Optional[str] = None


class OnboardingUpdate(BaseModel):
    role: Optional[str] = None
    start_date: Optional[str] = None
    next_followup_date: Optional[str] = None
    status: Optional[str] = None


class ChecklistToggle(BaseModel):
    item_id: str
    completed: bool
    note: Optional[str] = None


# ---------------------------------------------------------------------------
# Policies
# ---------------------------------------------------------------------------
class PolicyCreate(BaseModel):
    company_id: str
    category: str  # leave, attendance, code_of_conduct, remote_work, etc.
    title: str
    content: str = ""
    published: bool = False


class PolicyUpdate(BaseModel):
    category: Optional[str] = None
    title: Optional[str] = None
    content: Optional[str] = None
    published: Optional[bool] = None


# ---------------------------------------------------------------------------
# Training
# ---------------------------------------------------------------------------
class TrainingCreate(BaseModel):
    company_id: str
    title: str
    description: Optional[str] = None
    content: str = ""
    duration_minutes: Optional[int] = 120
    audience: str = "all_staff"  # all_staff|new_hires|selected


class TrainingUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    content: Optional[str] = None
    duration_minutes: Optional[int] = None
    audience: Optional[str] = None


class TrainingSendRequest(BaseModel):
    recipients: List[EmailStr] = []
    include_all_staff: bool = False
    include_new_hires: bool = False
    cc: List[EmailStr] = []
    subject: Optional[str] = None
    body_prefix: Optional[str] = None


# ---------------------------------------------------------------------------
# Offboarding
# ---------------------------------------------------------------------------
class OffboardingCreate(BaseModel):
    company_id: str
    employee_id: Optional[str] = None
    name: str
    email: EmailStr
    role: str
    exit_date: Optional[str] = None
    reason: Optional[str] = None


class OffboardingUpdate(BaseModel):
    exit_date: Optional[str] = None
    reason: Optional[str] = None
    status: Optional[str] = None


# ---------------------------------------------------------------------------
# Payroll
# ---------------------------------------------------------------------------
class SalaryStructure(BaseModel):
    basic: float = 0
    hra: float = 0
    special_allowance: float = 0
    other_allowance: float = 0
    bonus: float = 0


class PayrollEmployeeCreate(BaseModel):
    company_id: str
    name: str
    email: EmailStr
    employee_code: Optional[str] = None
    role: Optional[str] = None
    pan: Optional[str] = None
    bank_account: Optional[str] = None
    bank_ifsc: Optional[str] = None
    bank_name: Optional[str] = None
    salary_structure: SalaryStructure = Field(default_factory=SalaryStructure)
    annual_ctc: float = 0
    pf_applicable: bool = True
    esi_applicable: bool = True
    tds_regime: str = "new"
    pt_applicable: bool = True
    active: bool = True


class PayrollEmployeeUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[EmailStr] = None
    employee_code: Optional[str] = None
    role: Optional[str] = None
    pan: Optional[str] = None
    bank_account: Optional[str] = None
    bank_ifsc: Optional[str] = None
    bank_name: Optional[str] = None
    salary_structure: Optional[SalaryStructure] = None
    annual_ctc: Optional[float] = None
    pf_applicable: Optional[bool] = None
    esi_applicable: Optional[bool] = None
    tds_regime: Optional[str] = None
    pt_applicable: Optional[bool] = None
    active: Optional[bool] = None


class PayrollRunRequest(BaseModel):
    company_id: str
    month: int  # 1-12
    year: int


# ---------------------------------------------------------------------------
# Templates
# ---------------------------------------------------------------------------
class EmailTemplateCreate(BaseModel):
    company_id: Optional[str] = None  # null = global
    name: str
    category: str  # recruitment|onboarding|policy|training|offboarding|payroll|other
    stage: Optional[str] = None  # for recruitment
    subject: str
    body: str


class EmailTemplateUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    stage: Optional[str] = None
    subject: Optional[str] = None
    body: Optional[str] = None


# ---------------------------------------------------------------------------
# AI drafting
# ---------------------------------------------------------------------------
class DraftEmailRequest(BaseModel):
    candidate_id: Optional[str] = None
    onboarding_id: Optional[str] = None
    company_id: Optional[str] = None
    stage: Optional[str] = None  # recruitment stage
    kind: str = "recruitment_stage"  # recruitment_stage|onboarding|training|offboarding|generic
    context: Optional[str] = None
    tone: str = "warm-professional"


class DraftPolicyRequest(BaseModel):
    company_id: str
    category: str
    company_name: Optional[str] = None
    extra_notes: Optional[str] = None


class DraftTrainingRequest(BaseModel):
    company_id: str
    topic: str
    audience: str = "new hires"
    duration_minutes: int = 120


class DraftLetterRequest(BaseModel):
    kind: str  # offer|relieving|experience|no_dues
    employee_name: str
    role: str
    company_name: str
    start_date: Optional[str] = None
    exit_date: Optional[str] = None
    ctc: Optional[float] = None
    extra_notes: Optional[str] = None


# ---------------------------------------------------------------------------
# Loans & advances
# ---------------------------------------------------------------------------
class LoanCreate(BaseModel):
    company_id: str
    employee_id: str
    principal: float
    tenure_months: int = Field(..., ge=1, le=240)
    start_month: str = Field(..., description="YYYY-MM (first EMI month)")
    monthly_emi: Optional[float] = None  # if not provided, principal / tenure_months
    notes: Optional[str] = None


class LoanUpdate(BaseModel):
    principal: Optional[float] = None
    tenure_months: Optional[int] = None
    start_month: Optional[str] = None
    monthly_emi: Optional[float] = None
    notes: Optional[str] = None
    status: Optional[str] = None  # active|closed|paid


class LoanEMIOverride(BaseModel):
    month: str = Field(..., description="YYYY-MM")
    emi_amount: float
    note: Optional[str] = None


class PayslipTemplate(BaseModel):
    header_html: Optional[str] = None
    footer_html: Optional[str] = None
    show_ytd: Optional[bool] = None
    show_employer_contrib: Optional[bool] = None
    show_bank_details: Optional[bool] = None
    show_pan: Optional[bool] = None
    disclaimer: Optional[str] = None
    signature_label: Optional[str] = None
    company_logo_url: Optional[str] = None
    accent_color: Optional[str] = None


# ---------------------------------------------------------------------------
# Email sending
# ---------------------------------------------------------------------------
class SendEmailRequest(BaseModel):
    to: List[EmailStr]
    cc: List[EmailStr] = []
    subject: str
    body: str
    company_id: Optional[str] = None
    entity_type: Optional[str] = None
    entity_id: Optional[str] = None


# ---------------------------------------------------------------------------
# Notifications / tasks
# ---------------------------------------------------------------------------
class TaskFilter(BaseModel):
    scope: str = "today"  # today|week|month|overdue|all
    company_id: Optional[str] = None
    priority: Optional[str] = None
    assigned_to: Optional[str] = None
