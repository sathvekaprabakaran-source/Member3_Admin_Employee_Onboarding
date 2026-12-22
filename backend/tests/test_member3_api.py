import io
from datetime import date, timedelta

from docx import Document as DocxDocument
from reportlab.pdfgen import canvas

from conftest import get_auth_headers


def _make_sample_pdf(text: str = "Sample Certificate for Jane Doe 2026-01-15") -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(72, 720, text)
    c.drawString(72, 700, "Issued to: jane.doe@example.com")
    c.save()
    return buf.getvalue()


def _make_sample_docx(text: str = "Experience Certificate 2025-06-01") -> bytes:
    doc = DocxDocument()
    doc.add_paragraph(text)
    doc.add_paragraph("Verified employer statement.")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Health & Authentication
# ---------------------------------------------------------------------------
def test_health_and_root(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    r2 = client.get("/")
    assert r2.status_code == 200
    assert r2.json()["module"] == "member3"


def test_login_invalid_credentials(client):
    r = client.post("/api/v1/auth/login", json={"email": "admin@enterprise-hr.com", "password": "wrong"})
    assert r.status_code == 401


def test_unauthorized_access_blocked(client):
    assert client.get("/api/v1/dashboard/summary").status_code == 401
    assert client.get("/api/v1/employees").status_code == 401
    assert client.get("/api/v1/documents").status_code == 401
    assert client.get("/api/v1/offers").status_code == 401
    bad_headers = {"Authorization": "Bearer not.a.valid.jwt"}
    assert client.get("/api/v1/auth/me", headers=bad_headers).status_code == 401


def test_login_and_me_all_roles(client):
    admin_h = get_auth_headers(client, "admin@enterprise-hr.com", "Admin@2026!")
    hr_h = get_auth_headers(client, "hr@enterprise-hr.com", "HrAdmin@2026!")
    doc_h = get_auth_headers(client, "officer@enterprise-hr.com", "DocOfficer@2026!")
    mgr_h = get_auth_headers(client, "manager@enterprise-hr.com", "Manager@2026!")

    assert client.get("/api/v1/auth/me", headers=admin_h).json()["role"]["name"] == "super_admin"
    assert client.get("/api/v1/auth/me", headers=hr_h).json()["role"]["name"] == "hr_admin"
    assert client.get("/api/v1/auth/me", headers=doc_h).json()["role"]["name"] == "doc_officer"
    assert client.get("/api/v1/auth/me", headers=mgr_h).json()["role"]["name"] == "dept_manager"


# ---------------------------------------------------------------------------
# Role-Based Access Control (Backend Enforcement)
# ---------------------------------------------------------------------------
def test_rbac_enforcement(client):
    hr_h = get_auth_headers(client, "hr@enterprise-hr.com", "HrAdmin@2026!")
    doc_h = get_auth_headers(client, "officer@enterprise-hr.com", "DocOfficer@2026!")
    mgr_h = get_auth_headers(client, "manager@enterprise-hr.com", "Manager@2026!")

    # Only super_admin can manage users
    assert client.get("/api/v1/users", headers=hr_h).status_code == 403
    assert client.get("/api/v1/users", headers=doc_h).status_code == 403
    # Doc officer cannot create employees or offers
    assert client.get("/api/v1/offers", headers=doc_h).status_code == 403
    # Dept manager cannot access document verification or offers
    assert client.get("/api/v1/documents", headers=mgr_h).status_code == 403
    assert client.get("/api/v1/offers", headers=mgr_h).status_code == 403
    # Dept manager cannot view audit logs
    assert client.get("/api/v1/audit-logs", headers=mgr_h).status_code == 403


# ---------------------------------------------------------------------------
# Dashboard & Analytics
# ---------------------------------------------------------------------------
def test_dashboard_summary_live_db(client):
    admin_h = get_auth_headers(client, "admin@enterprise-hr.com", "Admin@2026!")
    r = client.get("/api/v1/dashboard/summary", headers=admin_h)
    assert r.status_code == 200
    data = r.json()
    assert data["kpis"]["total_candidates"] >= 6
    assert data["kpis"]["total_employees"] >= 6
    assert len(data["charts"]["recruitment_pipeline"]) == 6


# ---------------------------------------------------------------------------
# Candidates & Member 1 / Member 2 Mock Integration
# ---------------------------------------------------------------------------
def test_integration_status_and_ingest(client):
    hr_h = get_auth_headers(client, "hr@enterprise-hr.com", "HrAdmin@2026!")
    st = client.get("/api/v1/integrations/status", headers=hr_h)
    assert st.status_code == 200
    assert st.json()["mode"] == "mock"

    # Push Member 1 candidate
    m1_payload = {
        "candidate_id": "CAND-TEST-9001",
        "full_name": "Elena Vance",
        "email": "elena.vance@example.com",
        "phone": "+1-555-9001",
        "applied_position": "Full Stack Engineer",
        "department": "Engineering",
        "resume_filename": "Elena_Vance.pdf",
        "screening_score": 94.0,
        "screening_result": "Shortlisted",
    }
    r1 = client.post("/api/v1/integrations/member1/candidates", json=m1_payload, headers=hr_h)
    assert r1.status_code == 200
    assert r1.json()["created"] is True

    # Push Member 2 assessment
    m2_payload = {
        "candidate_id": "CAND-TEST-9001",
        "assessment_status": "Completed",
        "code_evaluation_score": 90.5,
        "assessment_result": "Passed",
        "feedback_summary": "Excellent React + FastAPI code quality.",
    }
    r2 = client.post("/api/v1/integrations/member2/assessments", json=m2_payload, headers=hr_h)
    assert r2.status_code == 200

    # Verify candidate reflects both M1 & M2 scores and admin update preserves them
    c_list = client.get("/api/v1/candidates?search=CAND-TEST-9001", headers=hr_h).json()["items"]
    assert len(c_list) == 1
    cand = c_list[0]
    assert cand["m1_screening_score"] == 94.0
    assert cand["m2_code_eval_score"] == 90.5

    upd = client.patch(
        f"/api/v1/candidates/{cand['id']}/admin-status",
        json={"final_selection_status": "Selected", "hr_remarks": "Approved for offer"},
        headers=hr_h,
    )
    assert upd.status_code == 200
    updated_cand = upd.json()
    assert updated_cand["final_selection_status"] == "Selected"
    assert updated_cand["m1_screening_score"] == 94.0
    assert updated_cand["m2_code_eval_score"] == 90.5


def test_integration_mock_sync(client):
    admin_h = get_auth_headers(client, "admin@enterprise-hr.com", "Admin@2026!")
    r = client.post("/api/v1/integrations/sync", headers=admin_h)
    assert r.status_code == 200
    assert r.json()["mode"] == "mock"


# ---------------------------------------------------------------------------
# Employees & Department Manager Scoping
# ---------------------------------------------------------------------------
def test_employee_crud_and_manager_scoping(client):
    hr_h = get_auth_headers(client, "hr@enterprise-hr.com", "HrAdmin@2026!")
    mgr_h = get_auth_headers(client, "manager@enterprise-hr.com", "Manager@2026!")

    depts = client.get("/api/v1/departments", headers=hr_h).json()
    eng = next(d for d in depts if d["code"] == "ENG")

    create_resp = client.post(
        "/api/v1/employees",
        json={
            "full_name": "Jordan Blake",
            "email": "jordan.blake@example.com",
            "department_id": eng["id"],
            "designation_title": "Frontend Engineer",
            "employment_status": "Pre-Onboarding",
            "salary_annual": 105000.0,
        },
        headers=hr_h,
    )
    assert create_resp.status_code == 201
    emp = create_resp.json()
    assert emp["employee_code"].startswith("EMP-")

    # Dept Manager (Engineering) can see only Engineering employees
    mgr_emps = client.get("/api/v1/employees", headers=mgr_h).json()["items"]
    assert all(e["department_id"] == eng["id"] for e in mgr_emps)


# ---------------------------------------------------------------------------
# Onboarding Workflow & Task Completion
# ---------------------------------------------------------------------------
def test_onboarding_task_progress(client):
    hr_h = get_auth_headers(client, "hr@enterprise-hr.com", "HrAdmin@2026!")
    obs = client.get("/api/v1/onboarding", headers=hr_h).json()
    assert len(obs) >= 3
    target = obs[0]
    detail = client.get(f"/api/v1/onboarding/{target['id']}", headers=hr_h).json()
    assert len(detail["tasks"]) == 11

    open_task = next((t for t in detail["tasks"] if t["status"] != "Completed"), None)
    if open_task:
        r = client.patch(
            f"/api/v1/onboarding/{target['id']}/tasks/{open_task['id']}",
            json={"status": "Completed", "remarks": "Verified in pytest"},
            headers=hr_h,
        )
        assert r.status_code == 200
        assert r.json()["progress_percentage"] >= detail["progress_percentage"]


# ---------------------------------------------------------------------------
# Smart Document Upload, Validation, Duplicate Detection & Human Review
# ---------------------------------------------------------------------------
def test_document_upload_pdf_docx_duplicate_and_verify(client):
    hr_h = get_auth_headers(client, "hr@enterprise-hr.com", "HrAdmin@2026!")
    doc_h = get_auth_headers(client, "officer@enterprise-hr.com", "DocOfficer@2026!")

    pdf_bytes = _make_sample_pdf()
    r1 = client.post(
        "/api/v1/documents/upload",
        data={"category": "Educational Certificate"},
        files={"file": ("degree.pdf", pdf_bytes, "application/pdf")},
        headers=hr_h,
    )
    assert r1.status_code == 201
    doc1 = r1.json()
    assert doc1["is_duplicate"] is False
    assert doc1["status"] == "Pending Review"
    assert "Sample Certificate" in (doc1["extracted_text"] or "")
    assert doc1["extracted_metadata"]["auto_authenticity_verified"] is False

    # Upload exact duplicate -> SHA-256 must detect it
    r2 = client.post(
        "/api/v1/documents/upload",
        data={"category": "Educational Certificate"},
        files={"file": ("degree_copy.pdf", pdf_bytes, "application/pdf")},
        headers=hr_h,
    )
    assert r2.status_code == 201
    doc2 = r2.json()
    assert doc2["is_duplicate"] is True
    assert doc2["duplicate_of_id"] == doc1["id"]

    # DOCX upload & extraction
    docx_bytes = _make_sample_docx()
    r3 = client.post(
        "/api/v1/documents/upload",
        data={"category": "Experience Certificate"},
        files={"file": ("exp.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        headers=hr_h,
    )
    assert r3.status_code == 201
    assert "Experience Certificate" in (r3.json()["extracted_text"] or "")

    # Human officer verifies doc1
    v_resp = client.patch(
        f"/api/v1/documents/{doc1['id']}/verify",
        json={"status": "Verified by HR", "comments": "Visually checked original."},
        headers=doc_h,
    )
    assert v_resp.status_code == 200
    assert v_resp.json()["status"] == "Verified by HR"

    # Authorized download works
    dl = client.get(f"/api/v1/documents/{doc1['id']}/download", headers=doc_h)
    assert dl.status_code == 200
    assert dl.content.startswith(b"%PDF")


def test_document_security_rejections(client):
    hr_h = get_auth_headers(client, "hr@enterprise-hr.com", "HrAdmin@2026!")

    # Disallowed extension (.exe)
    r_exe = client.post(
        "/api/v1/documents/upload",
        data={"category": "Other HR Document"},
        files={"file": ("malware.exe", b"MZ\x90\x00fake", "application/octet-stream")},
        headers=hr_h,
    )
    assert r_exe.status_code == 400

    # Empty file (0 bytes)
    r_empty = client.post(
        "/api/v1/documents/upload",
        data={"category": "Government ID"},
        files={"file": ("empty.pdf", b"", "application/pdf")},
        headers=hr_h,
    )
    assert r_empty.status_code == 400

    # Magic byte mismatch (text disguised as PDF)
    r_fake = client.post(
        "/api/v1/documents/upload",
        data={"category": "Government ID"},
        files={"file": ("fake.pdf", b"NOT_A_REAL_PDF_FILE", "application/pdf")},
        headers=hr_h,
    )
    assert r_fake.status_code == 400

    # Path traversal in filename is sanitized safely
    pdf_bytes = _make_sample_pdf("Traversal test 2026-02-01")
    r_trav = client.post(
        "/api/v1/documents/upload",
        data={"category": "Other HR Document"},
        files={"file": ("../../etc/passwd.pdf", pdf_bytes, "application/pdf")},
        headers=hr_h,
    )
    assert r_trav.status_code == 201
    assert ".." not in r_trav.json()["original_filename"]


# ---------------------------------------------------------------------------
# Offer Letter Generation & Downloads
# ---------------------------------------------------------------------------
def test_offer_letter_workflow(client):
    hr_h = get_auth_headers(client, "hr@enterprise-hr.com", "HrAdmin@2026!")
    cands = client.get("/api/v1/candidates", headers=hr_h).json()["items"]
    cand = cands[0]

    r = client.post(
        "/api/v1/offers",
        json={
            "candidate_id": cand["id"],
            "designation": "Senior Software Engineer",
            "department": cand["department"],
            "joining_date": (date.today() + timedelta(days=15)).isoformat(),
            "salary_annual": 135000.0,
            "salary_currency": "USD",
            "reporting_manager_name": "Elena Rostova",
            "generate_files": True,
        },
        headers=hr_h,
    )
    assert r.status_code == 201
    offer = r.json()
    assert offer["status"] == "Generated"

    # Preview
    prev = client.get(f"/api/v1/offers/{offer['id']}/preview", headers=hr_h)
    assert prev.status_code == 200

    # Download PDF & DOCX
    dl_pdf = client.get(f"/api/v1/offers/{offer['id']}/download/pdf", headers=hr_h)
    assert dl_pdf.status_code == 200
    assert dl_pdf.content.startswith(b"%PDF")

    dl_docx = client.get(f"/api/v1/offers/{offer['id']}/download/docx", headers=hr_h)
    assert dl_docx.status_code == 200
    assert dl_docx.content.startswith(b"PK")

    # Update status to Sent
    st = client.patch(f"/api/v1/offers/{offer['id']}/status", json={"status": "Sent"}, headers=hr_h)
    assert st.status_code == 200
    assert st.json()["status"] == "Sent"


# ---------------------------------------------------------------------------
# Notifications, Audit Logs & Reports Export
# ---------------------------------------------------------------------------
def test_notifications_audit_and_exports(client):
    admin_h = get_auth_headers(client, "admin@enterprise-hr.com", "Admin@2026!")

    notifs = client.get("/api/v1/notifications", headers=admin_h)
    assert notifs.status_code == 200
    assert client.get("/api/v1/notifications/unread-count", headers=admin_h).status_code == 200

    audits = client.get("/api/v1/audit-logs", headers=admin_h)
    assert audits.status_code == 200
    assert len(audits.json()) >= 1

    analytics = client.get("/api/v1/reports/analytics", headers=admin_h)
    assert analytics.status_code == 200

    for fmt in ("csv", "excel", "pdf"):
        exp = client.get(f"/api/v1/reports/export?report_type=employees&fmt={fmt}", headers=admin_h)
        assert exp.status_code == 200
        assert len(exp.content) > 50
