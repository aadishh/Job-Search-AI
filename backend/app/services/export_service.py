"""Export tailored resumes and cover letters to ATS-friendly PDF and DOCX files."""

import uuid
from pathlib import Path
from typing import Any, Dict, List

from docx import Document as DocxDocument
from docx.shared import Pt
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from app.core.config import Settings, get_settings


def _safe_text(val: Any) -> str:
    return str(val or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def export_resume_to_docx(
    user_id: uuid.UUID,
    version_id: uuid.UUID,
    content_json: Dict[str, Any],
    header_info: Dict[str, Any],
    settings: Settings | None = None,
) -> Path:
    """Render structured resume content into an ATS-friendly DOCX file."""
    cfg = settings or get_settings()
    out_dir = cfg.export_path / str(user_id)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"resume_{version_id}.docx"

    doc = DocxDocument()
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(10.5)

    full_name = header_info.get("full_name") or content_json.get("full_name") or "Candidate Resume"
    doc.add_heading(str(full_name), level=0)

    contact = [
        p
        for p in [
            header_info.get("email") or content_json.get("email"),
            header_info.get("phone") or content_json.get("phone"),
            header_info.get("location") or content_json.get("location"),
            header_info.get("linkedin_url"),
        ]
        if p
    ]
    if contact:
        doc.add_paragraph(" | ".join(str(c) for c in contact))

    summary = content_json.get("professional_summary") or content_json.get("summary")
    if summary:
        doc.add_heading("Professional Summary", level=1)
        doc.add_paragraph(str(summary))

    skills: List[str] = list(
        content_json.get("highlighted_skills") or content_json.get("technical_skills") or []
    )
    if skills:
        doc.add_heading("Skills", level=1)
        doc.add_paragraph(", ".join(str(s) for s in skills))

    experiences = (
        content_json.get("tailored_experiences") or content_json.get("experiences") or []
    )
    if experiences:
        doc.add_heading("Work Experience", level=1)
        for exp in experiences:
            title_line = f"{exp.get('job_title', '')} — {exp.get('company_name', '')}"
            p = doc.add_paragraph()
            run = p.add_run(title_line)
            run.bold = True
            dates = " - ".join(
                [
                    d
                    for d in [
                        exp.get("start_date"),
                        "Present" if exp.get("is_current") else exp.get("end_date"),
                    ]
                    if d
                ]
            )
            if dates or exp.get("location"):
                doc.add_paragraph(
                    " | ".join([str(x) for x in [dates, exp.get("location")] if x])
                )
            if exp.get("description"):
                doc.add_paragraph(str(exp["description"]))
            for ach in exp.get("achievements") or []:
                doc.add_paragraph(str(ach), style="List Bullet")

    projects = content_json.get("relevant_projects") or content_json.get("projects") or []
    if projects:
        doc.add_heading("Projects", level=1)
        for proj in projects:
            p = doc.add_paragraph()
            run = p.add_run(str(proj.get("name", "")))
            run.bold = True
            if proj.get("description"):
                doc.add_paragraph(str(proj["description"]))
            for hi in proj.get("highlights") or []:
                doc.add_paragraph(str(hi), style="List Bullet")

    education = content_json.get("education") or []
    if education:
        doc.add_heading("Education", level=1)
        for edu in education:
            deg = " in ".join(
                [str(x) for x in [edu.get("degree"), edu.get("field_of_study")] if x]
            )
            doc.add_paragraph(f"{deg} — {edu.get('institution', '')}")

    certs = content_json.get("certifications") or []
    if certs:
        doc.add_heading("Certifications", level=1)
        for cert in certs:
            doc.add_paragraph(
                f"{cert.get('name', '')} ({cert.get('issuing_organization', '')})",
                style="List Bullet",
            )

    doc.save(str(out_path))
    return out_path


def export_resume_to_pdf(
    user_id: uuid.UUID,
    version_id: uuid.UUID,
    content_json: Dict[str, Any],
    header_info: Dict[str, Any],
    settings: Settings | None = None,
) -> Path:
    """Render structured resume content into a clean ATS-friendly PDF file."""
    cfg = settings or get_settings()
    out_dir = cfg.export_path / str(user_id)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"resume_{version_id}.pdf"

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=LETTER,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
    )
    styles = getSampleStyleSheet()
    name_style = ParagraphStyle(
        "ResumeName", parent=styles["Heading1"], fontSize=18, spaceAfter=4
    )
    section_style = ParagraphStyle(
        "ResumeSection", parent=styles["Heading2"], fontSize=12, spaceBefore=10, spaceAfter=4
    )
    body_style = ParagraphStyle(
        "ResumeBody", parent=styles["Normal"], fontSize=10, leading=13, spaceAfter=3
    )

    story = []
    full_name = header_info.get("full_name") or content_json.get("full_name") or "Candidate Resume"
    story.append(Paragraph(_safe_text(full_name), name_style))

    contact = [
        p
        for p in [
            header_info.get("email") or content_json.get("email"),
            header_info.get("phone") or content_json.get("phone"),
            header_info.get("location") or content_json.get("location"),
        ]
        if p
    ]
    if contact:
        story.append(Paragraph(_safe_text(" | ".join(str(c) for c in contact)), body_style))

    summary = content_json.get("professional_summary") or content_json.get("summary")
    if summary:
        story.append(Paragraph("Professional Summary", section_style))
        story.append(Paragraph(_safe_text(summary), body_style))

    skills: List[str] = list(
        content_json.get("highlighted_skills") or content_json.get("technical_skills") or []
    )
    if skills:
        story.append(Paragraph("Skills", section_style))
        story.append(Paragraph(_safe_text(", ".join(str(s) for s in skills)), body_style))

    experiences = (
        content_json.get("tailored_experiences") or content_json.get("experiences") or []
    )
    if experiences:
        story.append(Paragraph("Work Experience", section_style))
        for exp in experiences:
            title_line = f"<b>{_safe_text(exp.get('job_title', ''))}</b> — {_safe_text(exp.get('company_name', ''))}"
            story.append(Paragraph(title_line, body_style))
            dates = " - ".join(
                [
                    d
                    for d in [
                        exp.get("start_date"),
                        "Present" if exp.get("is_current") else exp.get("end_date"),
                    ]
                    if d
                ]
            )
            if dates:
                story.append(Paragraph(_safe_text(dates), body_style))
            if exp.get("description"):
                story.append(Paragraph(_safe_text(exp["description"]), body_style))
            for ach in exp.get("achievements") or []:
                story.append(Paragraph(f"• {_safe_text(ach)}", body_style))
            story.append(Spacer(1, 4))

    projects = content_json.get("relevant_projects") or content_json.get("projects") or []
    if projects:
        story.append(Paragraph("Projects", section_style))
        for proj in projects:
            story.append(Paragraph(f"<b>{_safe_text(proj.get('name', ''))}</b>", body_style))
            if proj.get("description"):
                story.append(Paragraph(_safe_text(proj["description"]), body_style))
            for hi in proj.get("highlights") or []:
                story.append(Paragraph(f"• {_safe_text(hi)}", body_style))

    education = content_json.get("education") or []
    if education:
        story.append(Paragraph("Education", section_style))
        for edu in education:
            deg = " in ".join(
                [str(x) for x in [edu.get("degree"), edu.get("field_of_study")] if x]
            )
            story.append(
                Paragraph(
                    f"{_safe_text(deg)} — {_safe_text(edu.get('institution', ''))}",
                    body_style,
                )
            )

    certs = content_json.get("certifications") or []
    if certs:
        story.append(Paragraph("Certifications", section_style))
        for cert in certs:
            story.append(
                Paragraph(
                    f"• {_safe_text(cert.get('name', ''))} ({_safe_text(cert.get('issuing_organization', ''))})",
                    body_style,
                )
            )

    doc.build(story)
    return out_path


def export_text_to_pdf(
    user_id: uuid.UUID,
    prefix: str,
    item_id: uuid.UUID,
    title: str,
    content: str,
    settings: Settings | None = None,
) -> Path:
    """Export plain text (such as a cover letter) to a clean PDF."""
    cfg = settings or get_settings()
    out_dir = cfg.export_path / str(user_id)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{prefix}_{item_id}.pdf"

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=LETTER,
        leftMargin=0.8 * inch,
        rightMargin=0.8 * inch,
        topMargin=0.8 * inch,
        bottomMargin=0.8 * inch,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("CLTitle", parent=styles["Heading2"], fontSize=14, spaceAfter=12)
    body_style = ParagraphStyle("CLBody", parent=styles["Normal"], fontSize=10.5, leading=15, spaceAfter=8)

    story = [Paragraph(_safe_text(title), title_style)]
    for para in content.split("\n\n"):
        cleaned = para.strip().replace("\n", "<br/>")
        if cleaned:
            story.append(Paragraph(_safe_text(cleaned).replace("&lt;br/&gt;", "<br/>"), body_style))
    doc.build(story)
    return out_path


def export_text_to_docx(
    user_id: uuid.UUID,
    prefix: str,
    item_id: uuid.UUID,
    title: str,
    content: str,
    settings: Settings | None = None,
) -> Path:
    """Export plain text (such as a cover letter) to DOCX."""
    cfg = settings or get_settings()
    out_dir = cfg.export_path / str(user_id)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{prefix}_{item_id}.docx"

    doc = DocxDocument()
    doc.add_heading(title, level=1)
    for para in content.split("\n\n"):
        if para.strip():
            doc.add_paragraph(para.strip())
    doc.save(str(out_path))
    return out_path
