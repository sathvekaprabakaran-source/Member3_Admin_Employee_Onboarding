from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database.session import Base


def utcnow():
    return datetime.now(timezone.utc)


class TimestampMixin:
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


# ---------------------------------------------------------------------------
# Roles & Users
# ---------------------------------------------------------------------------
class Role(Base, TimestampMixin):
    __tablename__ = "m3_roles"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), unique=True, nullable=False, index=True)
    display_name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)

    users = relationship("User", back_populates="role")


class User(Base, TimestampMixin):
    __tablename__ = "m3_users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    full_name = Column(String(200), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    role_id = Column(Integer, ForeignKey("m3_roles.id"), nullable=False, index=True)
    department_id = Column(Integer, ForeignKey("m3_departments.id"), nullable=True, index=True)
    last_login_at = Column(DateTime(timezone=True), nullable=True)

    role = relationship("Role", back_populates="users")
    department = relationship("Department", foreign_keys=[department_id])


# ---------------------------------------------------------------------------
# Departments & Designations
# ---------------------------------------------------------------------------
class Department(Base, TimestampMixin):
    __tablename__ = "m3_departments"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(30), unique=True, nullable=False, index=True)
    name = Column(String(150), unique=True, nullable=False, index=True)
    description = Column(Text, nullable=True)
    manager_name = Column(String(200), nullable=True)
    manager_user_id = Column(Integer, ForeignKey("m3_users.id", use_alter=True, name="fk_dept_manager_user"), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)

    designations = relationship("Designation", back_populates="department")
    employees = relationship("Employee", back_populates="department")


class Designation(Base, TimestampMixin):
    __tablename__ = "m3_designations"
    __table_args__ = (UniqueConstraint("title", "department_id", name="uq_designation_title_dept"),)

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(150), nullable=False, index=True)
    level = Column(String(50), nullable=True)
    department_id = Column(Integer, ForeignKey("m3_departments.id"), nullable=False, index=True)
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)

    department = relationship("Department", back_populates="designations")


# ---------------------------------------------------------------------------
# Candidates (Integration References — Member 1 & Member 2 Owned Scores)
# ---------------------------------------------------------------------------
class Candidate(Base, TimestampMixin):
    __tablename__ = "m3_candidates"
    __table_args__ = (
        Index("ix_m3_candidates_dept_status", "department", "final_selection_status"),
    )

    id = Column(Integer, primary_key=True, index=True)
    # Stable cross-module Candidate ID shared across Member 1, Member 2, Member 3
    external_candidate_id = Column(String(64), unique=True, nullable=False, index=True)
    source_system = Column(String(64), default="mock_integration", nullable=False)

    # Core profile (received from Member 1)
    full_name = Column(String(200), nullable=False, index=True)
    email = Column(String(255), nullable=False, index=True)
    phone = Column(String(50), nullable=True)
    applied_position = Column(String(150), nullable=False, index=True)
    department = Column(String(150), nullable=False, index=True)
    resume_filename = Column(String(255), nullable=True)
    resume_url = Column(String(500), nullable=True)
    resume_summary = Column(Text, nullable=True)
    experience_years = Column(Float, nullable=True)
    skills_json = Column(JSON, nullable=True)

    # Member 1 AI Resume Screening Results (read-only from M3 perspective)
    m1_screening_score = Column(Float, nullable=True)
    m1_screening_result = Column(String(64), nullable=True)  # e.g., Shortlisted, Rejected, Pending
    m1_screened_at = Column(DateTime(timezone=True), nullable=True)
    m1_raw_payload = Column(JSON, nullable=True)

    # Member 2 Practical Assessment & AI Code Evaluation (read-only from M3 perspective)
    m2_assessment_status = Column(String(64), nullable=True)  # Not Started, In Progress, Completed
    m2_code_eval_score = Column(Float, nullable=True)
    m2_assessment_result = Column(String(64), nullable=True)  # Passed, Failed, Review, Pending
    m2_assessed_at = Column(DateTime(timezone=True), nullable=True)
    m2_raw_payload = Column(JSON, nullable=True)

    # Member 3 Administratively Managed Fields
    final_selection_status = Column(
        String(64),
        default="Under Review",
        nullable=False,
        index=True,
    )  # Under Review, Shortlisted, Assessment Completed, Selected, On Hold, Rejected, Converted to Employee
    hr_remarks = Column(Text, nullable=True)
    assigned_hr_id = Column(Integer, ForeignKey("m3_users.id"), nullable=True)
    selected_at = Column(DateTime(timezone=True), nullable=True)

    history = relationship("CandidateHistory", back_populates="candidate", cascade="all, delete-orphan")
    onboarding = relationship("Onboarding", back_populates="candidate", uselist=False)
    offers = relationship("OfferLetter", back_populates="candidate")


class CandidateHistory(Base):
    __tablename__ = "m3_candidate_history"

    id = Column(Integer, primary_key=True, index=True)
    candidate_id = Column(Integer, ForeignKey("m3_candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    source_module = Column(String(50), default="member3", nullable=False)  # member1, member2, member3
    action = Column(String(120), nullable=False)
    previous_value = Column(String(255), nullable=True)
    new_value = Column(String(255), nullable=True)
    remarks = Column(Text, nullable=True)
    actor_email = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    candidate = relationship("Candidate", back_populates="history")


# ---------------------------------------------------------------------------
# Employees
# ---------------------------------------------------------------------------
class Employee(Base, TimestampMixin):
    __tablename__ = "m3_employees"

    id = Column(Integer, primary_key=True, index=True)
    employee_code = Column(String(64), unique=True, nullable=False, index=True)
    candidate_id = Column(Integer, ForeignKey("m3_candidates.id"), nullable=True, unique=True)
    full_name = Column(String(200), nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    phone = Column(String(50), nullable=True)
    date_of_birth = Column(Date, nullable=True)
    address = Column(Text, nullable=True)
    emergency_contact = Column(String(200), nullable=True)

    department_id = Column(Integer, ForeignKey("m3_departments.id"), nullable=True, index=True)
    designation_id = Column(Integer, ForeignKey("m3_designations.id"), nullable=True, index=True)
    designation_title = Column(String(150), nullable=True)
    reporting_manager_id = Column(Integer, ForeignKey("m3_employees.id"), nullable=True)
    reporting_manager_name = Column(String(200), nullable=True)
    joining_date = Column(Date, nullable=True)
    employment_type = Column(String(50), default="Full-Time", nullable=False)
    employment_status = Column(
        String(50),
        default="Pre-Onboarding",
        nullable=False,
        index=True,
    )  # Pre-Onboarding, Active, On Leave, Inactive, Terminated
    work_location = Column(String(150), nullable=True)
    salary_annual = Column(Float, nullable=True)
    salary_currency = Column(String(10), default="USD", nullable=False)
    hr_remarks = Column(Text, nullable=True)

    department = relationship("Department", back_populates="employees")
    designation = relationship("Designation")
    candidate = relationship("Candidate")
    reporting_manager = relationship("Employee", remote_side=[id])
    history = relationship("EmployeeHistory", back_populates="employee", cascade="all, delete-orphan")
    documents = relationship("EmployeeDocument", back_populates="employee", cascade="all, delete-orphan")
    onboarding = relationship("Onboarding", back_populates="employee", uselist=False)
    offers = relationship("OfferLetter", back_populates="employee")


class EmployeeHistory(Base):
    __tablename__ = "m3_employee_history"

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("m3_employees.id", ondelete="CASCADE"), nullable=False, index=True)
    action = Column(String(120), nullable=False)
    details = Column(Text, nullable=True)
    actor_email = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    employee = relationship("Employee", back_populates="history")


# ---------------------------------------------------------------------------
# Onboarding & Tasks
# ---------------------------------------------------------------------------
class Onboarding(Base, TimestampMixin):
    __tablename__ = "m3_onboardings"

    id = Column(Integer, primary_key=True, index=True)
    candidate_id = Column(Integer, ForeignKey("m3_candidates.id"), nullable=True, unique=True, index=True)
    employee_id = Column(Integer, ForeignKey("m3_employees.id"), nullable=True, unique=True, index=True)
    assigned_hr_id = Column(Integer, ForeignKey("m3_users.id"), nullable=True, index=True)

    current_stage = Column(String(100), default="Candidate Selected", nullable=False)
    status = Column(
        String(50),
        default="In Progress",
        nullable=False,
        index=True,
    )  # Pending, In Progress, Completed, On Hold, Cancelled
    progress_percentage = Column(Float, default=0.0, nullable=False)
    start_date = Column(Date, nullable=True)
    target_completion_date = Column(Date, nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    internal_notes = Column(Text, nullable=True)

    candidate = relationship("Candidate", back_populates="onboarding")
    employee = relationship("Employee", back_populates="onboarding")
    assigned_hr = relationship("User", foreign_keys=[assigned_hr_id])
    tasks = relationship(
        "OnboardingTask",
        back_populates="onboarding",
        cascade="all, delete-orphan",
        order_by="OnboardingTask.stage_order",
    )


class OnboardingTask(Base, TimestampMixin):
    __tablename__ = "m3_onboarding_tasks"

    id = Column(Integer, primary_key=True, index=True)
    onboarding_id = Column(Integer, ForeignKey("m3_onboardings.id", ondelete="CASCADE"), nullable=False, index=True)
    stage_order = Column(Integer, default=1, nullable=False)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    category = Column(String(80), default="General", nullable=False)
    is_required = Column(Boolean, default=True, nullable=False)
    status = Column(
        String(40),
        default="Pending",
        nullable=False,
        index=True,
    )  # Pending, In Progress, Completed, Blocked, Skipped
    due_date = Column(Date, nullable=True, index=True)
    assigned_to_id = Column(Integer, ForeignKey("m3_users.id"), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    completed_by_email = Column(String(255), nullable=True)
    remarks = Column(Text, nullable=True)

    onboarding = relationship("Onboarding", back_populates="tasks")
    assigned_to = relationship("User", foreign_keys=[assigned_to_id])


# ---------------------------------------------------------------------------
# Employee Documents & Verification
# ---------------------------------------------------------------------------
class EmployeeDocument(Base, TimestampMixin):
    __tablename__ = "m3_employee_documents"
    __table_args__ = (
        Index("ix_m3_docs_sha256", "sha256_hash"),
    )

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("m3_employees.id", ondelete="CASCADE"), nullable=True, index=True)
    candidate_id = Column(Integer, ForeignKey("m3_candidates.id", ondelete="SET NULL"), nullable=True, index=True)
    category = Column(String(80), nullable=False, index=True)
    # Resume, Government ID, Educational Certificate, Experience Certificate,
    # Address Proof, Bank Details, Offer Letter, Other HR Document

    original_filename = Column(String(255), nullable=False)
    stored_filename = Column(String(255), unique=True, nullable=False)
    file_extension = Column(String(16), nullable=False)
    mime_type = Column(String(120), nullable=False)
    file_size_bytes = Column(Integer, nullable=False)
    sha256_hash = Column(String(64), nullable=False)
    is_duplicate = Column(Boolean, default=False, nullable=False)
    duplicate_of_id = Column(Integer, ForeignKey("m3_employee_documents.id"), nullable=True)

    # Smart extraction output (never auto-authenticates identity/certificates)
    extracted_text = Column(Text, nullable=True)
    extracted_metadata = Column(JSON, nullable=True)
    extraction_warnings = Column(JSON, nullable=True)

    # Human-verified status workflow
    status = Column(
        String(50),
        default="Pending Review",
        nullable=False,
        index=True,
    )  # Uploaded, Processing, Pending Review, Verified by HR, Rejected, Re-upload Required
    reviewer_comments = Column(Text, nullable=True)
    reviewed_by_id = Column(Integer, ForeignKey("m3_users.id"), nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    uploaded_by_id = Column(Integer, ForeignKey("m3_users.id"), nullable=True)
    assigned_officer_id = Column(Integer, ForeignKey("m3_users.id"), nullable=True)

    employee = relationship("Employee", back_populates="documents")
    candidate = relationship("Candidate")
    uploaded_by = relationship("User", foreign_keys=[uploaded_by_id])
    reviewed_by = relationship("User", foreign_keys=[reviewed_by_id])
    assigned_officer = relationship("User", foreign_keys=[assigned_officer_id])
    verifications = relationship(
        "DocumentVerification",
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="DocumentVerification.created_at.desc()",
    )


class DocumentVerification(Base):
    __tablename__ = "m3_document_verifications"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("m3_employee_documents.id", ondelete="CASCADE"), nullable=False, index=True)
    reviewer_id = Column(Integer, ForeignKey("m3_users.id"), nullable=True)
    reviewer_email = Column(String(255), nullable=True)
    previous_status = Column(String(50), nullable=True)
    new_status = Column(String(50), nullable=False)
    comments = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    document = relationship("EmployeeDocument", back_populates="verifications")
    reviewer = relationship("User", foreign_keys=[reviewer_id])


# ---------------------------------------------------------------------------
# Offer Letters
# ---------------------------------------------------------------------------
class OfferLetter(Base, TimestampMixin):
    __tablename__ = "m3_offer_letters"

    id = Column(Integer, primary_key=True, index=True)
    offer_number = Column(String(64), unique=True, nullable=False, index=True)
    version = Column(Integer, default=1, nullable=False)
    candidate_id = Column(Integer, ForeignKey("m3_candidates.id"), nullable=False, index=True)
    employee_id = Column(Integer, ForeignKey("m3_employees.id"), nullable=True, index=True)

    candidate_name = Column(String(200), nullable=False)
    candidate_email = Column(String(255), nullable=False)
    designation = Column(String(150), nullable=False)
    department = Column(String(150), nullable=False)
    joining_date = Column(Date, nullable=False)
    salary_annual = Column(Float, nullable=False)
    salary_currency = Column(String(10), default="USD", nullable=False)
    salary_breakdown = Column(JSON, nullable=True)
    reporting_manager_name = Column(String(200), nullable=True)
    work_location = Column(String(150), nullable=True)
    template_name = Column(String(150), default="offer_letter_template.docx", nullable=False)
    terms_and_conditions = Column(Text, nullable=True)
    company_details = Column(JSON, nullable=True)

    status = Column(
        String(40),
        default="Draft",
        nullable=False,
        index=True,
    )  # Draft, Generated, Sent, Accepted, Rejected, Expired
    docx_filename = Column(String(255), nullable=True)
    pdf_filename = Column(String(255), nullable=True)
    created_by_id = Column(Integer, ForeignKey("m3_users.id"), nullable=True)
    sent_at = Column(DateTime(timezone=True), nullable=True)
    responded_at = Column(DateTime(timezone=True), nullable=True)
    expires_at = Column(Date, nullable=True)
    response_notes = Column(Text, nullable=True)

    candidate = relationship("Candidate", back_populates="offers")
    employee = relationship("Employee", back_populates="offers")
    created_by = relationship("User", foreign_keys=[created_by_id])


# ---------------------------------------------------------------------------
# Notifications & Audit Logs
# ---------------------------------------------------------------------------
class Notification(Base):
    __tablename__ = "m3_notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("m3_users.id", ondelete="CASCADE"), nullable=True, index=True)
    target_role = Column(String(50), nullable=True, index=True)
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    category = Column(String(60), default="general", nullable=False)
    entity_type = Column(String(60), nullable=True)
    entity_id = Column(Integer, nullable=True)
    is_read = Column(Boolean, default=False, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "m3_audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("m3_users.id", ondelete="SET NULL"), nullable=True, index=True)
    user_email = Column(String(255), nullable=True)
    user_role = Column(String(50), nullable=True)
    action = Column(String(120), nullable=False, index=True)
    entity_type = Column(String(80), nullable=False, index=True)
    entity_id = Column(String(64), nullable=True)
    details = Column(JSON, nullable=True)
    ip_address = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
