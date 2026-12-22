from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import (
    ROLE_DEPT_MANAGER,
    ROLE_DOC_OFFICER,
    ROLE_HR_ADMIN,
    ROLE_SUPER_ADMIN,
    hash_password,
)
from app.models import (
    AuditLog,
    Candidate,
    CandidateHistory,
    Department,
    Designation,
    Employee,
    EmployeeHistory,
    Notification,
    OfferLetter,
    OnboardingTask,
    Role,
    User,
)
from app.services.offer_service import ensure_offer_template_exists, generate_offer_docx, generate_offer_pdf
from app.services.onboarding_service import create_onboarding_with_tasks, recalculate_onboarding_progress


def seed_database(db: Session) -> None:
    """Idempotent seed for roles, demo users, departments, designations, and realistic sample records."""
    ensure_offer_template_exists()

    # 1. Roles
    role_defs = [
        (ROLE_SUPER_ADMIN, "Super Admin", "Full system access including user and role management."),
        (ROLE_HR_ADMIN, "HR Admin", "Manage candidates, employees, onboarding, offer letters, and documents."),
        (ROLE_DOC_OFFICER, "Document Verification Officer", "Review, verify, approve, or reject employee documents."),
        (ROLE_DEPT_MANAGER, "Department Manager", "View assigned department employees and track onboarding."),
    ]
    roles_map = {}
    for name, display, desc in role_defs:
        role = db.query(Role).filter(Role.name == name).first()
        if not role:
            role = Role(name=name, display_name=display, description=desc)
            db.add(role)
            db.flush()
        roles_map[name] = role
    db.commit()

    # 2. Departments
    dept_defs = [
        ("ENG", "Engineering", "Software engineering, cloud infrastructure, and architecture.", "Elena Rostova"),
        ("PROD", "Product & Design", "Product strategy, UX/UI design, and user research.", "Marcus Chen"),
        ("HR", "Human Resources", "Talent acquisition, onboarding, and people operations.", "Priya Sharma"),
        ("FIN", "Finance", "Financial planning, accounting, and compliance.", "David Kim"),
        ("OPS", "Operations", "Business operations, IT support, and workplace services.", "Hannah Patel"),
    ]
    depts_map = {}
    for code, name, desc, mgr in dept_defs:
        dept = db.query(Department).filter(Department.code == code).first()
        if not dept:
            dept = Department(code=code, name=name, description=desc, manager_name=mgr, is_active=True)
            db.add(dept)
            db.flush()
        depts_map[name] = dept
    db.commit()

    # 3. Default Users (for independent development/testing)
    user_defs = [
        (settings.DEFAULT_ADMIN_EMAIL, "System Super Admin", settings.DEFAULT_ADMIN_PASSWORD, ROLE_SUPER_ADMIN, None),
        ("hr@enterprise-hr.com", "Priya Sharma (HR Admin)", "HrAdmin@2026!", ROLE_HR_ADMIN, depts_map["Human Resources"].id),
        ("officer@enterprise-hr.com", "James Wilson (Doc Officer)", "DocOfficer@2026!", ROLE_DOC_OFFICER, depts_map["Human Resources"].id),
        ("manager@enterprise-hr.com", "Elena Rostova (Eng Manager)", "Manager@2026!", ROLE_DEPT_MANAGER, depts_map["Engineering"].id),
    ]
    users_map = {}
    for email, full_name, pwd, role_name, dept_id in user_defs:
        user = db.query(User).filter(User.email == email).first()
        if not user:
            user = User(
                email=email,
                full_name=full_name,
                hashed_password=hash_password(pwd),
                role_id=roles_map[role_name].id,
                department_id=dept_id,
                is_active=True,
            )
            db.add(user)
            db.flush()
        users_map[role_name] = user
    db.commit()

    # Link Engineering dept manager user
    eng = depts_map["Engineering"]
    if not eng.manager_user_id:
        eng.manager_user_id = users_map[ROLE_DEPT_MANAGER].id
        db.commit()

    if not settings.SEED_SAMPLE_DATA:
        return

    # 4. Designations
    desig_defs = [
        ("Senior Backend Engineer", "L4", "Engineering"),
        ("Cloud DevOps Engineer", "L4", "Engineering"),
        ("Frontend Engineer", "L3", "Engineering"),
        ("Product Designer", "L3", "Product & Design"),
        ("Product Manager", "L4", "Product & Design"),
        ("People Operations Specialist", "L3", "Human Resources"),
        ("Financial Analyst", "L3", "Finance"),
        ("Operations Coordinator", "L2", "Operations"),
    ]
    desigs_map = {}
    for title, level, dept_name in desig_defs:
        dept = depts_map[dept_name]
        desig = (
            db.query(Designation)
            .filter(Designation.title == title, Designation.department_id == dept.id)
            .first()
        )
        if not desig:
            desig = Designation(title=title, level=level, department_id=dept.id, is_active=True)
            db.add(desig)
            db.flush()
        desigs_map[title] = desig
    db.commit()

    # Skip heavy sample records if candidates already exist
    if db.query(Candidate).count() > 0:
        return

    now = datetime.now(timezone.utc)
    today = date.today()
    hr_user = users_map[ROLE_HR_ADMIN]

    # 5. Candidates (clearly marked as mock_integration for standalone testing)
    cand_defs = [
        {
            "external_candidate_id": "CAND-2026-1001",
            "full_name": "Aarav Mehta",
            "email": "aarav.mehta@example.com",
            "phone": "+1-555-0141",
            "applied_position": "Senior Backend Engineer",
            "department": "Engineering",
            "resume_filename": "Aarav_Mehta_Resume.pdf",
            "resume_summary": "6 years Python, FastAPI, PostgreSQL, distributed microservices.",
            "experience_years": 6.0,
            "skills_json": ["Python", "FastAPI", "PostgreSQL", "Docker", "Redis"],
            "m1_screening_score": 91.5,
            "m1_screening_result": "Shortlisted",
            "m2_assessment_status": "Completed",
            "m2_code_eval_score": 93.0,
            "m2_assessment_result": "Passed",
            "final_selection_status": "Converted to Employee",
            "hr_remarks": "Strong architecture interview. Offer accepted.",
            "selected_at": now - timedelta(days=20),
        },
        {
            "external_candidate_id": "CAND-2026-1002",
            "full_name": "Maya Lin",
            "email": "maya.lin@example.com",
            "phone": "+1-555-0142",
            "applied_position": "Product Designer",
            "department": "Product & Design",
            "resume_filename": "Maya_Lin_Portfolio.pdf",
            "resume_summary": "4.5 years enterprise SaaS UX/UI systems, Figma, design tokens.",
            "experience_years": 4.5,
            "skills_json": ["Figma", "Design Systems", "Prototyping", "Accessibility"],
            "m1_screening_score": 86.0,
            "m1_screening_result": "Shortlisted",
            "m2_assessment_status": "Completed",
            "m2_code_eval_score": 84.5,
            "m2_assessment_result": "Passed",
            "final_selection_status": "Selected",
            "hr_remarks": "Selected by design panel. Offer letter sent.",
            "selected_at": now - timedelta(days=10),
        },
        {
            "external_candidate_id": "CAND-2026-1003",
            "full_name": "Daniel Brooks",
            "email": "daniel.brooks@example.com",
            "phone": "+1-555-0143",
            "applied_position": "Cloud DevOps Engineer",
            "department": "Engineering",
            "resume_filename": "Daniel_Brooks_CV.pdf",
            "resume_summary": "5 years AWS, Terraform, Kubernetes, CI/CD observability.",
            "experience_years": 5.0,
            "skills_json": ["AWS", "Kubernetes", "Terraform", "GitHub Actions"],
            "m1_screening_score": 88.2,
            "m1_screening_result": "Shortlisted",
            "m2_assessment_status": "Completed",
            "m2_code_eval_score": 89.0,
            "m2_assessment_result": "Passed",
            "final_selection_status": "Selected",
            "hr_remarks": "Pending offer acceptance confirmation.",
            "selected_at": now - timedelta(days=6),
        },
        {
            "external_candidate_id": "CAND-2026-1004",
            "full_name": "Sofia Alvarez",
            "email": "sofia.alvarez@example.com",
            "phone": "+1-555-0144",
            "applied_position": "People Operations Specialist",
            "department": "Human Resources",
            "resume_filename": "Sofia_Alvarez_HR.pdf",
            "resume_summary": "3.5 years talent onboarding, HR compliance, employee experience.",
            "experience_years": 3.5,
            "skills_json": ["Onboarding", "HRIS", "Compliance", "Employee Relations"],
            "m1_screening_score": 83.0,
            "m1_screening_result": "Shortlisted",
            "m2_assessment_status": "In Progress",
            "m2_code_eval_score": None,
            "m2_assessment_result": "Pending",
            "final_selection_status": "Shortlisted",
            "hr_remarks": "Awaiting practical HR case study completion.",
            "selected_at": None,
        },
        {
            "external_candidate_id": "CAND-2026-1005",
            "full_name": "Liam O'Connor",
            "email": "liam.oconnor@example.com",
            "phone": "+1-555-0145",
            "applied_position": "Financial Analyst",
            "department": "Finance",
            "resume_filename": "Liam_OConnor_Resume.pdf",
            "resume_summary": "4 years FP&A, SaaS unit economics, SQL, variance reporting.",
            "experience_years": 4.0,
            "skills_json": ["FP&A", "Excel", "SQL", "Forecasting"],
            "m1_screening_score": 79.4,
            "m1_screening_result": "Shortlisted",
            "m2_assessment_status": "Completed",
            "m2_code_eval_score": 71.0,
            "m2_assessment_result": "Review Required",
            "final_selection_status": "Assessment Completed",
            "hr_remarks": "Finance lead reviewing SQL section.",
            "selected_at": None,
        },
        {
            "external_candidate_id": "CAND-2026-1006",
            "full_name": "Noah Sterling",
            "email": "noah.sterling@example.com",
            "phone": "+1-555-0146",
            "applied_position": "Frontend Engineer",
            "department": "Engineering",
            "resume_filename": "Noah_Sterling_Resume.pdf",
            "resume_summary": "2 years React, Bootstrap, REST APIs.",
            "experience_years": 2.0,
            "skills_json": ["React", "JavaScript", "Bootstrap"],
            "m1_screening_score": 62.0,
            "m1_screening_result": "Rejected",
            "m2_assessment_status": "Not Started",
            "m2_code_eval_score": None,
            "m2_assessment_result": "Pending",
            "final_selection_status": "Rejected",
            "hr_remarks": "Did not meet minimum experience threshold.",
            "selected_at": None,
        },
    ]
    cands = {}
    for cdata in cand_defs:
        cand = Candidate(
            source_system="mock_integration",
            m1_screened_at=now - timedelta(days=25),
            m2_assessed_at=(now - timedelta(days=15)) if cdata["m2_code_eval_score"] is not None else None,
            assigned_hr_id=hr_user.id,
            **cdata,
        )
        db.add(cand)
        db.flush()
        db.add(
            CandidateHistory(
                candidate_id=cand.id,
                source_module="member1",
                action="AI Resume Screening Received (Mock)",
                new_value=f"{cand.m1_screening_result} ({cand.m1_screening_score}%)",
                actor_email="member1-mock@integration.local",
            )
        )
        if cand.m2_assessment_status == "Completed":
            db.add(
                CandidateHistory(
                    candidate_id=cand.id,
                    source_module="member2",
                    action="AI Code Evaluation Received (Mock)",
                    new_value=f"{cand.m2_assessment_result} ({cand.m2_code_eval_score}%)",
                    actor_email="member2-mock@integration.local",
                )
            )
        cands[cand.external_candidate_id] = cand
    db.commit()

    # 6. Employees
    emp_defs = [
        ("EMP-2026-0001", "Elena Rostova", "elena.rostova@enterprise-hr.local", "+1-555-0101", "Engineering", "Senior Backend Engineer", None, None, today - timedelta(days=420), "Active", 145000.0, None),
        ("EMP-2026-0002", "Marcus Chen", "marcus.chen@enterprise-hr.local", "+1-555-0102", "Product & Design", "Product Manager", None, None, today - timedelta(days=340), "Active", 132000.0, None),
        ("EMP-2026-0003", "Priya Sharma", "priya.sharma@enterprise-hr.local", "+1-555-0103", "Human Resources", "People Operations Specialist", None, None, today - timedelta(days=290), "Active", 92000.0, None),
        ("EMP-2026-0004", "David Kim", "david.kim@enterprise-hr.local", "+1-555-0104", "Finance", "Financial Analyst", None, None, today - timedelta(days=180), "Active", 98000.0, None),
        ("EMP-2026-0005", "Hannah Patel", "hannah.patel@enterprise-hr.local", "+1-555-0105", "Operations", "Operations Coordinator", None, None, today - timedelta(days=95), "Active", 74000.0, None),
        ("EMP-2026-0006", "Aarav Mehta", "aarav.mehta@example.com", "+1-555-0141", "Engineering", "Senior Backend Engineer", "Elena Rostova", None, today - timedelta(days=5), "Active", 128000.0, cands["CAND-2026-1001"].id),
    ]
    emps = {}
    for code, name, email, phone, dept_name, desig_title, mgr_name, mgr_id, jdate, status_val, sal, cand_id in emp_defs:
        emp = Employee(
            employee_code=code,
            candidate_id=cand_id,
            full_name=name,
            email=email,
            phone=phone,
            department_id=depts_map[dept_name].id,
            designation_id=desigs_map[desig_title].id,
            designation_title=desig_title,
            reporting_manager_id=mgr_id,
            reporting_manager_name=mgr_name,
            joining_date=jdate,
            employment_status=status_val,
            work_location="Head Office / Hybrid",
            salary_annual=sal,
            salary_currency="USD",
        )
        db.add(emp)
        db.flush()
        db.add(
            EmployeeHistory(
                employee_id=emp.id,
                action="Employee Record Created",
                details=f"Initial employee record created with status '{status_val}'.",
                actor_email=settings.DEFAULT_ADMIN_EMAIL,
            )
        )
        emps[code] = emp
    db.commit()

    # 7. Onboarding workflows
    ob1 = create_onboarding_with_tasks(
        db,
        candidate=cands["CAND-2026-1001"],
        employee=emps["EMP-2026-0006"],
        assigned_hr_id=hr_user.id,
        start_date=today - timedelta(days=20),
        target_completion_date=today - timedelta(days=2),
        internal_notes="Completed all 11 onboarding milestones smoothly.",
    )
    for t in db.query(OnboardingTask).filter(OnboardingTask.onboarding_id == ob1.id).all():
        t.status = "Completed"
        t.completed_at = now - timedelta(days=2)
        t.completed_by_email = hr_user.email
    db.commit()
    recalculate_onboarding_progress(db, ob1)

    ob2 = create_onboarding_with_tasks(
        db,
        candidate=cands["CAND-2026-1002"],
        assigned_hr_id=hr_user.id,
        start_date=today - timedelta(days=10),
        target_completion_date=today + timedelta(days=12),
        internal_notes="Offer accepted; waiting for document uploads.",
    )
    for t in db.query(OnboardingTask).filter(OnboardingTask.onboarding_id == ob2.id).all():
        if t.stage_order <= 4:
            t.status = "Completed"
            t.completed_at = now - timedelta(days=3)
            t.completed_by_email = hr_user.email
        elif t.stage_order == 5:
            t.status = "In Progress"
            t.due_date = today - timedelta(days=1)  # one overdue sample task for alerts
    db.commit()
    recalculate_onboarding_progress(db, ob2)

    ob3 = create_onboarding_with_tasks(
        db,
        candidate=cands["CAND-2026-1003"],
        assigned_hr_id=hr_user.id,
        start_date=today - timedelta(days=6),
        target_completion_date=today + timedelta(days=16),
        internal_notes="Offer letter generated; awaiting candidate signature.",
    )
    for t in db.query(OnboardingTask).filter(OnboardingTask.onboarding_id == ob3.id).all():
        if t.stage_order <= 2:
            t.status = "Completed"
            t.completed_at = now - timedelta(days=2)
            t.completed_by_email = hr_user.email
    db.commit()
    recalculate_onboarding_progress(db, ob3)

    # 8. Sample Offer Letters (with generated DOCX & PDF files)
    offer_defs = [
        ("OFR-2026-0001", cands["CAND-2026-1001"], emps["EMP-2026-0006"], "Senior Backend Engineer", "Engineering", today - timedelta(days=5), 128000.0, "Elena Rostova", "Accepted"),
        ("OFR-2026-0002", cands["CAND-2026-1002"], None, "Product Designer", "Product & Design", today + timedelta(days=14), 108000.0, "Marcus Chen", "Accepted"),
        ("OFR-2026-0003", cands["CAND-2026-1003"], None, "Cloud DevOps Engineer", "Engineering", today + timedelta(days=21), 124000.0, "Elena Rostova", "Sent"),
    ]
    for off_no, cand, emp, desig, dept, jdate, sal, mgr, st in offer_defs:
        off = OfferLetter(
            offer_number=off_no,
            version=1,
            candidate_id=cand.id,
            employee_id=emp.id if emp else None,
            candidate_name=cand.full_name,
            candidate_email=cand.email,
            designation=desig,
            department=dept,
            joining_date=jdate,
            salary_annual=sal,
            salary_currency="USD",
            reporting_manager_name=mgr,
            work_location="Head Office / Hybrid",
            company_details={
                "name": settings.COMPANY_NAME,
                "address": settings.COMPANY_ADDRESS,
                "email": settings.COMPANY_EMAIL,
                "phone": settings.COMPANY_PHONE,
            },
            status=st,
            created_by_id=hr_user.id,
            sent_at=now - timedelta(days=8) if st in ("Sent", "Accepted") else None,
            responded_at=now - timedelta(days=4) if st == "Accepted" else None,
            expires_at=today + timedelta(days=14),
        )
        db.add(off)
        db.flush()
        off.docx_filename = generate_offer_docx(off)
        off.pdf_filename = generate_offer_pdf(off)
    db.commit()

    # 9. Notifications & Audit Logs
    db.add_all(
        [
            Notification(
                title="Onboarding Task Overdue",
                message="Maya Lin's task 'Employee Details Collected' is past due date.",
                category="overdue",
                target_role=ROLE_HR_ADMIN,
                entity_type="onboarding",
                entity_id=ob2.id,
            ),
            Notification(
                title="Offer Accepted",
                message="Maya Lin accepted Offer Letter OFR-2026-0002.",
                category="offer",
                target_role=ROLE_HR_ADMIN,
                entity_type="offer",
                entity_id=2,
            ),
            Notification(
                title="Onboarding Completed",
                message="Aarav Mehta completed onboarding and is now an Active employee.",
                category="onboarding",
                target_role=ROLE_SUPER_ADMIN,
                entity_type="employee",
                entity_id=emps["EMP-2026-0006"].id,
            ),
        ]
    )
    db.add(
        AuditLog(
            user_id=users_map[ROLE_SUPER_ADMIN].id,
            user_email=users_map[ROLE_SUPER_ADMIN].email,
            user_role=ROLE_SUPER_ADMIN,
            action="SYSTEM_SEED_INITIALIZED",
            entity_type="system",
            entity_id="m3",
            details={"note": "Seeded initial roles, departments, sample candidates, employees, offers, and onboarding workflows."},
        )
    )
    db.commit()
