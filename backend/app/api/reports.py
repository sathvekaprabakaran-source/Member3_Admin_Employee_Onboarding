from datetime import date, datetime
from typing import Any, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.security import ROLE_DEPT_MANAGER, ROLE_HR_ADMIN, ROLE_SUPER_ADMIN
from app.database import get_db
from app.models import Candidate, Department, Employee, EmployeeDocument, OfferLetter, Onboarding, User
from app.services.report_service import export_csv, export_excel, export_pdf

router = APIRouter(prefix="/reports", tags=["Workforce Analytics & Reports"])


def _build_report_dataset(
    db: Session,
    report_type: str,
    department: Optional[str],
    status: Optional[str],
    date_from: Optional[date],
    date_to: Optional[date],
) -> Tuple[str, List[str], List[List[Any]]]:
    dept_map = {d.id: d.name for d in db.query(Department).all()}
    if report_type == "employees":
        q = db.query(Employee)
        if department:
            d_obj = db.query(Department).filter(Department.name == department).first()
            q = q.filter(Employee.department_id == (d_obj.id if d_obj else -1))
        if status:
            q = q.filter(Employee.employment_status == status)
        if date_from:
            q = q.filter(Employee.joining_date >= date_from)
        if date_to:
            q = q.filter(Employee.joining_date <= date_to)
        rows = [
            [
                e.employee_code,
                e.full_name,
                e.email,
                dept_map.get(e.department_id, "Unassigned"),
                e.designation_title or "",
                e.reporting_manager_name or "",
                e.joining_date.isoformat() if e.joining_date else "",
                e.employment_status,
            ]
            for e in q.order_by(Employee.employee_code).all()
        ]
        return (
            "Employee Directory Report",
            ["Employee ID", "Name", "Email", "Department", "Designation", "Manager", "Joining Date", "Status"],
            rows,
        )

    if report_type == "candidates":
        q = db.query(Candidate)
        if department:
            q = q.filter(Candidate.department == department)
        if status:
            q = q.filter(Candidate.final_selection_status == status)
        if date_from:
            q = q.filter(Candidate.created_at >= datetime.combine(date_from, datetime.min.time()))
        if date_to:
            q = q.filter(Candidate.created_at <= datetime.combine(date_to, datetime.max.time()))
        rows = [
            [
                c.external_candidate_id,
                c.full_name,
                c.email,
                c.department,
                c.applied_position,
                c.m1_screening_score,
                c.m2_code_eval_score,
                c.final_selection_status,
            ]
            for c in q.order_by(Candidate.created_at.desc()).all()
        ]
        return (
            "Candidate Pipeline Report",
            ["Candidate ID", "Name", "Email", "Department", "Position", "M1 Screening %", "M2 Code Eval %", "Final Status"],
            rows,
        )

    if report_type == "onboarding":
        q = db.query(Onboarding)
        if status:
            q = q.filter(Onboarding.status == status)
        rows = []
        for o in q.order_by(Onboarding.updated_at.desc()).all():
            name = o.employee.full_name if o.employee else (o.candidate.full_name if o.candidate else f"#{o.id}")
            dept = dept_map.get(o.employee.department_id, "") if o.employee else (o.candidate.department if o.candidate else "")
            if department and dept != department:
                continue
            rows.append(
                [
                    o.id,
                    name,
                    dept,
                    o.current_stage,
                    f"{o.progress_percentage}%",
                    o.status,
                    o.target_completion_date.isoformat() if o.target_completion_date else "",
                ]
            )
        return (
            "Employee Onboarding Report",
            ["ID", "Person", "Department", "Current Stage", "Progress", "Status", "Target Date"],
            rows,
        )

    if report_type == "offers":
        q = db.query(OfferLetter)
        if department:
            q = q.filter(OfferLetter.department == department)
        if status:
            q = q.filter(OfferLetter.status == status)
        rows = [
            [
                o.offer_number,
                o.version,
                o.candidate_name,
                o.department,
                o.designation,
                f"{o.salary_currency} {o.salary_annual:,.2f}",
                o.joining_date.isoformat() if o.joining_date else "",
                o.status,
            ]
            for o in q.order_by(OfferLetter.created_at.desc()).all()
        ]
        return (
            "Offer Letters Report",
            ["Offer #", "Ver", "Candidate", "Department", "Designation", "Annual Salary", "Joining Date", "Status"],
            rows,
        )

    raise HTTPException(status_code=400, detail="Invalid report_type. Choose: employees, candidates, onboarding, offers")


@router.get("/analytics")
def get_analytics(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_DEPT_MANAGER])),
):
    employees = db.query(Employee).all()
    candidates = db.query(Candidate).all()
    onboardings = db.query(Onboarding).all()
    docs = db.query(EmployeeDocument).all()
    offers = db.query(OfferLetter).all()

    ob_total = len(onboardings)
    ob_done = sum(1 for o in onboardings if o.status == "Completed")
    ob_rate = round((ob_done / ob_total) * 100.0, 1) if ob_total else 0.0

    off_total = len(offers)
    off_acc = sum(1 for o in offers if o.status == "Accepted")
    off_rate = round((off_acc / off_total) * 100.0, 1) if off_total else 0.0

    cand_total = len(candidates)
    cand_sel = sum(1 for c in candidates if c.final_selection_status in ("Selected", "Converted to Employee"))
    sel_rate = round((cand_sel / cand_total) * 100.0, 1) if cand_total else 0.0

    return {
        "total_employees": len(employees),
        "active_employees": sum(1 for e in employees if e.employment_status == "Active"),
        "onboarding_completion_rate": ob_rate,
        "offer_acceptance_rate": off_rate,
        "candidate_selection_rate": sel_rate,
        "pending_document_verification": sum(
            1 for d in docs if d.status in ("Uploaded", "Processing", "Pending Review", "Re-upload Required")
        ),
        "total_offers": off_total,
        "offers_accepted": off_acc,
        "offers_rejected": sum(1 for o in offers if o.status == "Rejected"),
    }


@router.get("/export")
def export_report(
    report_type: str = Query("employees"),
    fmt: str = Query("csv"),
    department: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_SUPER_ADMIN, ROLE_HR_ADMIN, ROLE_DEPT_MANAGER])),
):
    title, headers, rows = _build_report_dataset(db, report_type, department, status, date_from, date_to)
    fmt_lower = fmt.lower()
    fname = f"member3_{report_type}_report"
    if fmt_lower == "csv":
        data = export_csv(headers, rows)
        return Response(
            content=data,
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{fname}.csv"'},
        )
    if fmt_lower in ("xlsx", "excel"):
        data = export_excel(title, headers, rows)
        return Response(
            content=data,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{fname}.xlsx"'},
        )
    if fmt_lower == "pdf":
        subtitle = f"Generated on {date.today().isoformat()} | Filter dept={department or 'All'}, status={status or 'All'}"
        data = export_pdf(title, headers, rows, subtitle=subtitle)
        return Response(
            content=data,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{fname}.pdf"'},
        )
    raise HTTPException(status_code=400, detail="Unsupported export format. Choose: csv, excel, pdf")
