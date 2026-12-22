from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ORMBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Generic Pagination & Messages
# ---------------------------------------------------------------------------
class MessageResponse(BaseModel):
    message: str
    detail: Optional[Any] = None


class PaginatedResponse(BaseModel):
    items: List[Any]
    total: int
    page: int
    page_size: int
    total_pages: int


# ---------------------------------------------------------------------------
# Roles & Auth & Users
# ---------------------------------------------------------------------------
class RoleOut(ORMBase):
    id: int
    name: str
    display_name: str
    description: Optional[str] = None


class UserOut(ORMBase):
    id: int
    email: str
    full_name: str
    is_active: bool
    role_id: int
    department_id: Optional[int] = None
    last_login_at: Optional[datetime] = None
    role: RoleOut
    created_at: datetime


class UserCreate(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    full_name: str = Field(..., min_length=2, max_length=200)
    password: str = Field(..., min_length=8, max_length=128)
    role_name: str
    department_id: Optional[int] = None


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=200)
    role_name: Optional[str] = None
    department_id: Optional[int] = None
    is_active: Optional[bool] = None
    password: Optional[str] = Field(None, min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut


class RefreshTokenRequest(BaseModel):
    refresh_token: str


# ---------------------------------------------------------------------------
# Departments & Designations
# ---------------------------------------------------------------------------
class DepartmentBase(BaseModel):
    code: str = Field(..., min_length=2, max_length=30)
    name: str = Field(..., min_length=2, max_length=150)
    description: Optional[str] = None
    manager_name: Optional[str] = None
    manager_user_id: Optional[int] = None
    is_active: bool = True


class DepartmentCreate(DepartmentBase):
    pass


class DepartmentUpdate(BaseModel):
    code: Optional[str] = Field(None, min_length=2, max_length=30)
    name: Optional[str] = Field(None, min_length=2, max_length=150)
    description: Optional[str] = None
    manager_name: Optional[str] = None
    manager_user_id: Optional[int] = None
    is_active: Optional[bool] = None


class DepartmentOut(DepartmentBase, ORMBase):
    id: int
    employee_count: int = 0
    created_at: datetime
    updated_at: datetime


class DesignationBase(BaseModel):
    title: str = Field(..., min_length=2, max_length=150)
    level: Optional[str] = None
    department_id: int
    description: Optional[str] = None
    is_active: bool = True


class DesignationCreate(DesignationBase):
    pass


class DesignationUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=2, max_length=150)
    level: Optional[str] = None
    department_id: Optional[int] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


class DesignationOut(DesignationBase, ORMBase):
    id: int
    department_name: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Candidates & Integration Contracts (Member 1 & Member 2)
# ---------------------------------------------------------------------------
class CandidateHistoryOut(ORMBase):
    id: int
    source_module: str
    action: str
    previous_value: Optional[str] = None
    new_value: Optional[str] = None
    remarks: Optional[str] = None
    actor_email: Optional[str] = None
    created_at: datetime


class CandidateOut(ORMBase):
    id: int
    external_candidate_id: str
    source_system: str
    full_name: str
    email: str
    phone: Optional[str] = None
    applied_position: str
    department: str
    resume_filename: Optional[str] = None
    resume_url: Optional[str] = None
    resume_summary: Optional[str] = None
    experience_years: Optional[float] = None
    skills_json: Optional[List[str]] = None

    # Member 1 owned (read-only in M3)
    m1_screening_score: Optional[float] = None
    m1_screening_result: Optional[str] = None
    m1_screened_at: Optional[datetime] = None

    # Member 2 owned (read-only in M3)
    m2_assessment_status: Optional[str] = None
    m2_code_eval_score: Optional[float] = None
    m2_assessment_result: Optional[str] = None
    m2_assessed_at: Optional[datetime] = None

    # Member 3 managed
    final_selection_status: str
    hr_remarks: Optional[str] = None
    assigned_hr_id: Optional[int] = None
    selected_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class CandidateDetailOut(CandidateOut):
    history: List[CandidateHistoryOut] = []
    has_onboarding: bool = False
    onboarding_id: Optional[int] = None
    has_employee: bool = False
    employee_id: Optional[int] = None
    offer_count: int = 0


class CandidateAdminUpdate(BaseModel):
    """Only updates Member 3 administratively managed fields; never overwrites M1/M2 scores."""
    final_selection_status: Optional[str] = None
    hr_remarks: Optional[str] = None
    assigned_hr_id: Optional[int] = None


class Member1CandidateIngestPayload(BaseModel):
    """Integration contract: Candidate + AI Resume Screening result from Member 1."""
    candidate_id: str = Field(..., min_length=3, max_length=64)
    full_name: str = Field(..., min_length=2, max_length=200)
    email: EmailStr
    phone: Optional[str] = None
    applied_position: str
    department: str
    resume_filename: Optional[str] = None
    resume_url: Optional[str] = None
    resume_summary: Optional[str] = None
    experience_years: Optional[float] = None
    skills: Optional[List[str]] = None
    screening_score: float = Field(..., ge=0, le=100)
    screening_result: str  # Shortlisted, Rejected, Pending Review
    screened_at: Optional[datetime] = None


class Member2AssessmentIngestPayload(BaseModel):
    """Integration contract: Practical Assessment & AI Code Eval from Member 2."""
    candidate_id: str = Field(..., min_length=3, max_length=64)
    assessment_status: str  # Not Started, In Progress, Completed
    code_evaluation_score: Optional[float] = Field(None, ge=0, le=100)
    assessment_result: str  # Passed, Failed, Review Required, Pending
    assessed_at: Optional[datetime] = None
    feedback_summary: Optional[str] = None


# ---------------------------------------------------------------------------
# Employees
# ---------------------------------------------------------------------------
class EmployeeHistoryOut(ORMBase):
    id: int
    action: str
    details: Optional[str] = None
    actor_email: Optional[str] = None
    created_at: datetime


class EmployeeCreate(BaseModel):
    candidate_id: Optional[int] = None
    full_name: str = Field(..., min_length=2, max_length=200)
    email: EmailStr
    phone: Optional[str] = None
    date_of_birth: Optional[date] = None
    address: Optional[str] = None
    emergency_contact: Optional[str] = None
    department_id: Optional[int] = None
    designation_id: Optional[int] = None
    designation_title: Optional[str] = None
    reporting_manager_id: Optional[int] = None
    reporting_manager_name: Optional[str] = None
    joining_date: Optional[date] = None
    employment_type: str = "Full-Time"
    employment_status: str = "Pre-Onboarding"
    work_location: Optional[str] = None
    salary_annual: Optional[float] = None
    salary_currency: str = "USD"
    hr_remarks: Optional[str] = None


class EmployeeUpdate(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    date_of_birth: Optional[date] = None
    address: Optional[str] = None
    emergency_contact: Optional[str] = None
    department_id: Optional[int] = None
    designation_id: Optional[int] = None
    designation_title: Optional[str] = None
    reporting_manager_id: Optional[int] = None
    reporting_manager_name: Optional[str] = None
    joining_date: Optional[date] = None
    employment_type: Optional[str] = None
    employment_status: Optional[str] = None
    work_location: Optional[str] = None
    salary_annual: Optional[float] = None
    salary_currency: Optional[str] = None
    hr_remarks: Optional[str] = None


class EmployeeOut(ORMBase):
    id: int
    employee_code: str
    candidate_id: Optional[int] = None
    full_name: str
    email: str
    phone: Optional[str] = None
    date_of_birth: Optional[date] = None
    address: Optional[str] = None
    emergency_contact: Optional[str] = None
    department_id: Optional[int] = None
    department_name: Optional[str] = None
    designation_id: Optional[int] = None
    designation_title: Optional[str] = None
    reporting_manager_id: Optional[int] = None
    reporting_manager_name: Optional[str] = None
    joining_date: Optional[date] = None
    employment_type: str
    employment_status: str
    work_location: Optional[str] = None
    salary_annual: Optional[float] = None
    salary_currency: str
    hr_remarks: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class EmployeeDetailOut(EmployeeOut):
    history: List[EmployeeHistoryOut] = []
    document_count: int = 0
    verified_document_count: int = 0
    onboarding_id: Optional[int] = None
    onboarding_progress: Optional[float] = None
    offer_count: int = 0


# ---------------------------------------------------------------------------
# Onboarding & Tasks
# ---------------------------------------------------------------------------
class OnboardingTaskCreate(BaseModel):
    stage_order: int = 12
    title: str = Field(..., min_length=2, max_length=200)
    description: Optional[str] = None
    category: str = "General"
    is_required: bool = True
    due_date: Optional[date] = None
    assigned_to_id: Optional[int] = None


class OnboardingTaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None  # Pending, In Progress, Completed, Blocked, Skipped
    due_date: Optional[date] = None
    assigned_to_id: Optional[int] = None
    remarks: Optional[str] = None


class OnboardingTaskOut(ORMBase):
    id: int
    onboarding_id: int
    stage_order: int
    title: str
    description: Optional[str] = None
    category: str
    is_required: bool
    status: str
    due_date: Optional[date] = None
    is_overdue: bool = False
    assigned_to_id: Optional[int] = None
    assigned_to_name: Optional[str] = None
    completed_at: Optional[datetime] = None
    completed_by_email: Optional[str] = None
    remarks: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class OnboardingCreate(BaseModel):
    candidate_id: Optional[int] = None
    employee_id: Optional[int] = None
    assigned_hr_id: Optional[int] = None
    start_date: Optional[date] = None
    target_completion_date: Optional[date] = None
    internal_notes: Optional[str] = None


class OnboardingUpdate(BaseModel):
    assigned_hr_id: Optional[int] = None
    current_stage: Optional[str] = None
    status: Optional[str] = None
    target_completion_date: Optional[date] = None
    internal_notes: Optional[str] = None


class OnboardingOut(ORMBase):
    id: int
    candidate_id: Optional[int] = None
    employee_id: Optional[int] = None
    person_name: str = ""
    person_email: str = ""
    department_name: str = ""
    position_title: str = ""
    assigned_hr_id: Optional[int] = None
    assigned_hr_name: Optional[str] = None
    current_stage: str
    status: str
    progress_percentage: float
    start_date: Optional[date] = None
    target_completion_date: Optional[date] = None
    completed_at: Optional[datetime] = None
    internal_notes: Optional[str] = None
    total_tasks: int = 0
    completed_tasks: int = 0
    pending_tasks: int = 0
    overdue_tasks: int = 0
    created_at: datetime
    updated_at: datetime


class OnboardingDetailOut(OnboardingOut):
    tasks: List[OnboardingTaskOut] = []


# ---------------------------------------------------------------------------
# Documents & Verification
# ---------------------------------------------------------------------------
class DocumentVerificationOut(ORMBase):
    id: int
    document_id: int
    reviewer_id: Optional[int] = None
    reviewer_email: Optional[str] = None
    previous_status: Optional[str] = None
    new_status: str
    comments: Optional[str] = None
    created_at: datetime


class DocumentVerifyRequest(BaseModel):
    status: str  # Verified by HR, Rejected, Re-upload Required, Pending Review
    comments: Optional[str] = None


class DocumentOut(ORMBase):
    id: int
    employee_id: Optional[int] = None
    employee_name: Optional[str] = None
    candidate_id: Optional[int] = None
    candidate_name: Optional[str] = None
    category: str
    original_filename: str
    file_extension: str
    mime_type: str
    file_size_bytes: int
    sha256_hash: str
    is_duplicate: bool
    duplicate_of_id: Optional[int] = None
    extracted_text: Optional[str] = None
    extracted_metadata: Optional[Dict[str, Any]] = None
    extraction_warnings: Optional[List[str]] = None
    status: str
    reviewer_comments: Optional[str] = None
    reviewed_by_id: Optional[int] = None
    reviewed_at: Optional[datetime] = None
    assigned_officer_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime


class DocumentDetailOut(DocumentOut):
    verifications: List[DocumentVerificationOut] = []


# ---------------------------------------------------------------------------
# Offer Letters
# ---------------------------------------------------------------------------
class OfferLetterCreate(BaseModel):
    candidate_id: int
    employee_id: Optional[int] = None
    designation: str
    department: str
    joining_date: date
    salary_annual: float = Field(..., gt=0)
    salary_currency: str = "USD"
    salary_breakdown: Optional[Dict[str, Any]] = None
    reporting_manager_name: Optional[str] = None
    work_location: Optional[str] = None
    terms_and_conditions: Optional[str] = None
    expires_at: Optional[date] = None
    generate_files: bool = True


class OfferLetterStatusUpdate(BaseModel):
    status: str  # Draft, Generated, Sent, Accepted, Rejected, Expired
    response_notes: Optional[str] = None


class OfferLetterOut(ORMBase):
    id: int
    offer_number: str
    version: int
    candidate_id: int
    employee_id: Optional[int] = None
    candidate_name: str
    candidate_email: str
    designation: str
    department: str
    joining_date: date
    salary_annual: float
    salary_currency: str
    salary_breakdown: Optional[Dict[str, Any]] = None
    reporting_manager_name: Optional[str] = None
    work_location: Optional[str] = None
    template_name: str
    terms_and_conditions: Optional[str] = None
    company_details: Optional[Dict[str, Any]] = None
    status: str
    docx_filename: Optional[str] = None
    pdf_filename: Optional[str] = None
    sent_at: Optional[datetime] = None
    responded_at: Optional[datetime] = None
    expires_at: Optional[date] = None
    response_notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Notifications & Audit Logs
# ---------------------------------------------------------------------------
class NotificationOut(ORMBase):
    id: int
    user_id: Optional[int] = None
    target_role: Optional[str] = None
    title: str
    message: str
    category: str
    entity_type: Optional[str] = None
    entity_id: Optional[int] = None
    is_read: bool
    created_at: datetime


class AuditLogOut(ORMBase):
    id: int
    user_id: Optional[int] = None
    user_email: Optional[str] = None
    user_role: Optional[str] = None
    action: str
    entity_type: str
    entity_id: Optional[str] = None
    details: Optional[Dict[str, Any]] = None
    ip_address: Optional[str] = None
    created_at: datetime
