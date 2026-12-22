import uuid
from datetime import date
from pathlib import Path
from typing import Any, Dict

from docx import Document as DocxDocument
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.core.config import settings
from app.core.security import safe_resolve_storage_path
from app.models import OfferLetter


DEFAULT_TERMS_PLACEHOLDER = (
    "This offer letter is generated using administrator-approved terms. "
    "Replace this placeholder with your organization's legal and HR-approved "
    "employment terms, probation conditions, confidentiality clauses, and benefits summary."
)


def ensure_offer_template_exists() -> Path:
    """Create a professional baseline DOCX offer letter template if missing."""
    template_path = settings.templates_path / "offer_letter_template.docx"
    if template_path.exists():
        return template_path

    doc = DocxDocument()
    for section in doc.sections:
        section.top_margin = Inches(0.8)
        section.bottom_margin = Inches(0.8)
        section.left_margin = Inches(0.9)
        section.right_margin = Inches(0.9)

    header_p = doc.add_paragraph()
    header_p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = header_p.add_run("{{COMPANY_NAME}}")
    run.bold = True
    run.font.size = Pt(18)
    run.font.color.rgb = RGBColor(0x0F, 0x2B, 0x5B)

    sub = doc.add_paragraph("{{COMPANY_ADDRESS}} | {{COMPANY_EMAIL}} | {{COMPANY_PHONE}}")
    sub.runs[0].font.size = Pt(9)
    sub.runs[0].font.color.rgb = RGBColor(0x64, 0x74, 0x8B)

    doc.add_paragraph("")
    title = doc.add_paragraph()
    t_run = title.add_run("OFFER OF EMPLOYMENT")
    t_run.bold = True
    t_run.font.size = Pt(14)
    t_run.font.color.rgb = RGBColor(0x1E, 0x3A, 0x8A)

    doc.add_paragraph("Offer Reference: {{OFFER_NUMBER}} (Version {{VERSION}})")
    doc.add_paragraph("Date: {{ISSUE_DATE}}")
    doc.add_paragraph("")
    doc.add_paragraph("Dear {{CANDIDATE_NAME}},")
    doc.add_paragraph(
        "We are pleased to extend this formal offer of employment for the position of "
        "{{DESIGNATION}} in the {{DEPARTMENT}} department at {{COMPANY_NAME}}."
    )

    doc.add_paragraph("Offer Summary:").runs[0].bold = True
    table = doc.add_table(rows=6, cols=2)
    table.style = "Table Grid"
    rows = [
        ("Designation", "{{DESIGNATION}}"),
        ("Department", "{{DEPARTMENT}}"),
        ("Proposed Joining Date", "{{JOINING_DATE}}"),
        ("Annual Compensation", "{{SALARY_DISPLAY}}"),
        ("Reporting Manager", "{{REPORTING_MANAGER}}"),
        ("Work Location", "{{WORK_LOCATION}}"),
    ]
    for idx, (label, val) in enumerate(rows):
        table.cell(idx, 0).text = label
        table.cell(idx, 0).paragraphs[0].runs[0].bold = True
        table.cell(idx, 1).text = val

    doc.add_paragraph("")
    doc.add_paragraph("Terms and Conditions:").runs[0].bold = True
    doc.add_paragraph("{{TERMS_AND_CONDITIONS}}")

    doc.add_paragraph("")
    doc.add_paragraph("Sincerely,")
    doc.add_paragraph("Human Resources Department\n{{COMPANY_NAME}}")

    doc.add_paragraph("")
    doc.add_paragraph("Candidate Acceptance: ___________________________    Date: _______________")

    doc.save(str(template_path))
    return template_path


def _replace_placeholders(doc: DocxDocument, mapping: Dict[str, str]) -> None:
    def _replace_in_paragraph(p):
        full = p.text
        updated = full
        for k, v in mapping.items():
            if k in updated:
                updated = updated.replace(k, v)
        if updated != full:
            for r in p.runs:
                r.text = ""
            if p.runs:
                p.runs[0].text = updated
            else:
                p.add_run(updated)

    for p in doc.paragraphs:
        _replace_in_paragraph(p)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    _replace_in_paragraph(p)


def build_offer_mapping(offer: OfferLetter) -> Dict[str, str]:
    company = offer.company_details or {}
    return {
        "{{COMPANY_NAME}}": company.get("name", settings.COMPANY_NAME),
        "{{COMPANY_ADDRESS}}": company.get("address", settings.COMPANY_ADDRESS),
        "{{COMPANY_EMAIL}}": company.get("email", settings.COMPANY_EMAIL),
        "{{COMPANY_PHONE}}": company.get("phone", settings.COMPANY_PHONE),
        "{{OFFER_NUMBER}}": offer.offer_number,
        "{{VERSION}}": str(offer.version),
        "{{ISSUE_DATE}}": date.today().isoformat(),
        "{{CANDIDATE_NAME}}": offer.candidate_name,
        "{{CANDIDATE_EMAIL}}": offer.candidate_email,
        "{{DESIGNATION}}": offer.designation,
        "{{DEPARTMENT}}": offer.department,
        "{{JOINING_DATE}}": offer.joining_date.isoformat() if offer.joining_date else "TBD",
        "{{SALARY_DISPLAY}}": f"{offer.salary_currency} {offer.salary_annual:,.2f}",
        "{{REPORTING_MANAGER}}": offer.reporting_manager_name or "To be assigned",
        "{{WORK_LOCATION}}": offer.work_location or "Head Office / Hybrid",
        "{{TERMS_AND_CONDITIONS}}": offer.terms_and_conditions or DEFAULT_TERMS_PLACEHOLDER,
    }


def generate_offer_docx(offer: OfferLetter) -> str:
    template_path = ensure_offer_template_exists()
    doc = DocxDocument(str(template_path))
    _replace_placeholders(doc, build_offer_mapping(offer))

    offers_dir = settings.storage_path / "offers"
    filename = f"{offer.offer_number}_v{offer.version}_{uuid.uuid4().hex[:8]}.docx"
    out_path = safe_resolve_storage_path(offers_dir, filename)
    doc.save(str(out_path))
    return filename


def generate_offer_pdf(offer: OfferLetter) -> str:
    mapping = build_offer_mapping(offer)
    offers_dir = settings.storage_path / "offers"
    filename = f"{offer.offer_number}_v{offer.version}_{uuid.uuid4().hex[:8]}.pdf"
    out_path = safe_resolve_storage_path(offers_dir, filename)

    pdf = SimpleDocTemplate(
        str(out_path),
        pagesize=LETTER,
        rightMargin=0.8 * inch,
        leftMargin=0.8 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
    )
    styles = getSampleStyleSheet()
    brand_style = ParagraphStyle(
        "Brand", parent=styles["Heading1"], fontSize=18, textColor=colors.HexColor("#0F2B5B"), spaceAfter=2
    )
    sub_style = ParagraphStyle(
        "Sub", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#64748B"), spaceAfter=10
    )
    section_style = ParagraphStyle(
        "Section", parent=styles["Heading2"], fontSize=12, textColor=colors.HexColor("#1E3A8A"), spaceBefore=12, spaceAfter=6
    )
    body_style = ParagraphStyle("Body", parent=styles["Normal"], fontSize=10, leading=15, spaceAfter=8)

    story = [
        Paragraph(mapping["{{COMPANY_NAME}}"], brand_style),
        Paragraph(
            f"{mapping['{{COMPANY_ADDRESS}}']} | {mapping['{{COMPANY_EMAIL}}']} | {mapping['{{COMPANY_PHONE}}']}",
            sub_style,
        ),
        HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#1E3A8A"), spaceAfter=12),
        Paragraph("OFFER OF EMPLOYMENT", section_style),
        Paragraph(
            f"<b>Offer Reference:</b> {mapping['{{OFFER_NUMBER}}']} (Version {mapping['{{VERSION}}']})<br/>"
            f"<b>Issue Date:</b> {mapping['{{ISSUE_DATE}}']}<br/>"
            f"<b>Candidate Email:</b> {mapping['{{CANDIDATE_EMAIL}}']}",
            body_style,
        ),
        Spacer(1, 8),
        Paragraph(f"Dear {mapping['{{CANDIDATE_NAME}}']},", body_style),
        Paragraph(
            f"We are pleased to extend this formal offer of employment for the position of "
            f"<b>{mapping['{{DESIGNATION}}']}</b> in the <b>{mapping['{{DEPARTMENT}}']}</b> department "
            f"at {mapping['{{COMPANY_NAME}}']}.",
            body_style,
        ),
        Spacer(1, 6),
    ]

    table_data = [
        ["Field", "Details"],
        ["Designation", mapping["{{DESIGNATION}}"]],
        ["Department", mapping["{{DEPARTMENT}}"]],
        ["Proposed Joining Date", mapping["{{JOINING_DATE}}"]],
        ["Annual Compensation", mapping["{{SALARY_DISPLAY}}"]],
        ["Reporting Manager", mapping["{{REPORTING_MANAGER}}"]],
        ["Work Location", mapping["{{WORK_LOCATION}}"]],
    ]
    tbl = Table(table_data, colWidths=[2.3 * inch, 4.4 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F2B5B")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("PADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.append(tbl)
    story.append(Spacer(1, 10))
    story.append(Paragraph("Terms and Conditions", section_style))
    story.append(Paragraph(mapping["{{TERMS_AND_CONDITIONS}}"].replace("\n", "<br/>"), body_style))
    story.append(Spacer(1, 18))
    story.append(Paragraph(f"Sincerely,<br/><b>Human Resources Department</b><br/>{mapping['{{COMPANY_NAME}}']}", body_style))
    story.append(Spacer(1, 20))
    story.append(
        Paragraph(
            "Candidate Signature: ____________________________ &nbsp;&nbsp;&nbsp; Date: ________________",
            body_style,
        )
    )
    pdf.build(story)
    return filename


def get_offer_file_path(filename: str) -> Path:
    offers_dir = settings.storage_path / "offers"
    return safe_resolve_storage_path(offers_dir, filename)
