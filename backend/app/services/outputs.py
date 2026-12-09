import base64
import io
import logging
from pathlib import Path
import re
import subprocess
from typing import Optional
from uuid import uuid4

from docx import Document as DocxDocument
from docx.shared import Inches as DocxInches, Pt as DocxPt, RGBColor as DocxRGB
import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor as PptxRGB
from pptx.util import Inches as PptxInches, Pt as PptxPt
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.core.config import get_settings
from app.models.meeting import GeneratedOutput, Meeting
from app.schemas.output import OutputGenerateRequest
from app.services.gemini_client import generate_speech_wav_bytes

logger = logging.getLogger(__name__)

THEMES = {
    "navy-indigo": {"bg": (15, 23, 42), "card": (30, 41, 59), "accent": (99, 102, 241), "text": (248, 250, 252), "muted": (148, 163, 184), "hex": "#4f46e5"},
    "slate-emerald": {"bg": (15, 23, 42), "card": (30, 41, 59), "accent": (16, 185, 129), "text": (248, 250, 252), "muted": (148, 163, 184), "hex": "#10b981"},
    "charcoal-violet": {"bg": (24, 24, 27), "card": (39, 39, 42), "accent": (139, 92, 246), "text": (250, 250, 250), "muted": (161, 161, 170), "hex": "#8b5cf6"},
    "clean-light": {"bg": (248, 250, 252), "card": (255, 255, 255), "accent": (79, 70, 229), "text": (15, 23, 42), "muted": (100, 116, 139), "hex": "#4f46e5"},
}


def _decode_logo_bytes(logo_data_url: Optional[str]) -> Optional[bytes]:
    if not logo_data_url:
        return None
    match = re.match(r"^data:image/[a-zA-Z0-9.+-]+;base64,(.+)$", logo_data_url.strip())
    if not match:
        return None
    try:
        return base64.b64decode(match.group(1))
    except Exception:
        return None


def _select_summary(meeting: Meeting, req: OutputGenerateRequest) -> str:
    if req.report_type == "quick_summary" or req.summary_length == "concise":
        return meeting.summary or meeting.executive_summary or meeting.detailed_summary or "No summary generated."
    if req.report_type == "executive_summary":
        return meeting.executive_summary or meeting.summary or meeting.detailed_summary or "No summary generated."
    if req.summary_length == "detailed" or req.report_type in {"detailed_summary", "formal_mom"}:
        return meeting.detailed_summary or meeting.summary or "No summary generated."
    return meeting.summary or meeting.detailed_summary or "No summary generated."


def build_report_model(meeting: Meeting, req: OutputGenerateRequest) -> dict:
    """Single canonical data structure shared across all generated output formats."""
    report_title = (req.title or meeting.title or "Meeting Intelligence Report").strip()
    org_name = (req.organization_name or meeting.organization or "AUTO_MINUTES").strip()
    summary_text = _select_summary(meeting, req)
    sections = set(req.sections or [])

    if req.report_type == "action_items":
        sections = {"overview", "action_items", "recommendations"}

    return {
        "title": report_title,
        "organization": org_name,
        "report_type": req.report_type,
        "meeting_date": meeting.meeting_date or meeting.created_at.strftime("%Y-%m-%d"),
        "meeting_type": meeting.meeting_type,
        "language": req.language or meeting.language,
        "participants": meeting.participants or [],
        "duration_minutes": round((meeting.duration_seconds or 0.0) / 60.0, 1),
        "summary": summary_text,
        "topics": meeting.key_topics or [],
        "discussions": meeting.important_discussions or [],
        "decisions": [
            {"text": d.text, "owner": d.owner, "ref": d.source_ref or "-"}
            for d in meeting.decisions
        ],
        "action_items": [
            {
                "task": a.task,
                "owner": a.owner,
                "deadline": a.deadline or a.due_date or "Unconfirmed",
                "priority": a.priority.upper(),
                "status": a.status.replace("_", " ").title(),
            }
            for a in meeting.action_items
        ],
        "unresolved_issues": [
            {"text": q.text, "kind": "Open Question", "status": "Resolved" if q.resolved else "Open"}
            for q in meeting.open_questions
        ]
        + [
            {"text": r.text, "kind": f"Risk ({r.severity})", "status": "Mitigated" if r.mitigated else "Active"}
            for r in meeting.risks
        ],
        "recommendations": meeting.recommendations or [],
        "sections": sections,
        "theme": THEMES.get(req.theme, THEMES["navy-indigo"]),
    }


def render_preview_text(model: dict) -> str:
    lines = [
        f"{model['organization']} — {model['title']}",
        f"Report Type: {model['report_type'].replace('_', ' ').title()} | Date: {model['meeting_date']} | Language: {model['language']}",
        f"Participants: {', '.join(model['participants']) or 'Not specified'}",
        "",
    ]
    secs = model["sections"]
    if "summary" in secs or not secs:
        lines.extend(["SUMMARY", model["summary"], ""])
    if "topics" in secs and model["topics"]:
        lines.append("KEY TOPICS")
        for t in model["topics"]:
            lines.append(f"- {t.get('topic', '')}: {t.get('summary', '')}")
        lines.append("")
    if "discussions" in secs and model["discussions"]:
        lines.append("IMPORTANT DISCUSSIONS")
        for d in model["discussions"]:
            lines.append(f"- {d.get('topic', '')}: {d.get('summary', '')}")
        lines.append("")
    if "decisions" in secs and model["decisions"]:
        lines.append("DECISIONS")
        for d in model["decisions"]:
            lines.append(f"- {d['text']} (Owner: {d['owner']})")
        lines.append("")
    if "action_items" in secs and model["action_items"]:
        lines.append("ACTION ITEMS")
        for a in model["action_items"]:
            lines.append(f"- [{a['priority']}] {a['task']} — {a['owner']} | Due: {a['deadline']} ({a['status']})")
        lines.append("")
    if "unresolved_issues" in secs and model["unresolved_issues"]:
        lines.append("UNRESOLVED ISSUES & RISKS")
        for u in model["unresolved_issues"]:
            lines.append(f"- [{u['kind']}] {u['text']} ({u['status']})")
        lines.append("")
    if "recommendations" in secs and model["recommendations"]:
        lines.append("FOLLOW-UP RECOMMENDATIONS")
        for r in model["recommendations"]:
            lines.append(f"- {r.get('title', '')}: {r.get('rationale', '')}")
    return "\n".join(lines).strip()


def _generate_pdf(model: dict, out_path: Path, logo_bytes: Optional[bytes]) -> None:
    styles = getSampleStyleSheet()
    accent_hex = model["theme"]["hex"]
    title_style = ParagraphStyle("AMTitle", parent=styles["Title"], fontSize=20, textColor=colors.HexColor("#0f172a"), spaceAfter=6)
    h2_style = ParagraphStyle("AMH2", parent=styles["Heading2"], fontSize=13, textColor=colors.HexColor(accent_hex), spaceBefore=12, spaceAfter=6)
    body_style = ParagraphStyle("AMBody", parent=styles["BodyText"], fontSize=10, leading=14, textColor=colors.HexColor("#1e293b"))
    meta_style = ParagraphStyle("AMMeta", parent=styles["BodyText"], fontSize=9, textColor=colors.HexColor("#475569"))

    story = []
    if logo_bytes:
        try:
            img = RLImage(io.BytesIO(logo_bytes), width=1.1 * inch, height=0.55 * inch)
            story.append(img)
            story.append(Spacer(1, 6))
        except Exception:
            pass

    story.append(Paragraph(model["organization"].upper(), ParagraphStyle("Org", parent=meta_style, textColor=colors.HexColor(accent_hex))))
    story.append(Paragraph(model["title"], title_style))
    story.append(Paragraph(f"Date: {model['meeting_date']}  |  Type: {model['meeting_type']}  |  Duration: {model['duration_minutes']} min", meta_style))
    story.append(Paragraph(f"Participants: {', '.join(model['participants']) or 'Not specified'}", meta_style))
    story.append(Spacer(1, 12))

    secs = model["sections"]
    if "summary" in secs or not secs:
        story.append(Paragraph("Meeting Summary", h2_style))
        for para in model["summary"].split("\n\n"):
            if para.strip():
                story.append(Paragraph(para.strip().replace("\n", "<br/>"), body_style))
                story.append(Spacer(1, 4))

    if "topics" in secs and model["topics"]:
        story.append(Paragraph("Key Topics", h2_style))
        for t in model["topics"]:
            story.append(Paragraph(f"<b>{t.get('topic', '')}</b>: {t.get('summary', '')}", body_style))

    if "decisions" in secs and model["decisions"]:
        story.append(Paragraph("Key Decisions", h2_style))
        rows = [["Decision", "Owner", "Ref"]]
        for d in model["decisions"]:
            rows.append([Paragraph(d["text"], body_style), d["owner"], d["ref"]])
        tbl = Table(rows, colWidths=[4.2 * inch, 1.3 * inch, 1.0 * inch])
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("PADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(tbl)

    if "action_items" in secs and model["action_items"]:
        story.append(Paragraph("Action Items", h2_style))
        rows = [["Task", "Owner", "Deadline", "Priority", "Status"]]
        for a in model["action_items"]:
            rows.append([Paragraph(a["task"], body_style), a["owner"], a["deadline"], a["priority"], a["status"]])
        tbl = Table(rows, colWidths=[2.7 * inch, 1.1 * inch, 1.1 * inch, 0.8 * inch, 0.8 * inch])
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(accent_hex)),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("PADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(tbl)

    if "unresolved_issues" in secs and model["unresolved_issues"]:
        story.append(Paragraph("Unresolved Issues & Risks", h2_style))
        for u in model["unresolved_issues"]:
            story.append(Paragraph(f"• <b>[{u['kind']}]</b> {u['text']} ({u['status']})", body_style))

    if "recommendations" in secs and model["recommendations"]:
        story.append(Paragraph("Follow-Up Recommendations", h2_style))
        for r in model["recommendations"]:
            story.append(Paragraph(f"• <b>{r.get('title', '')}</b>: {r.get('rationale', '')}", body_style))

    def _draw_chrome(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#64748b"))
        canvas.drawString(0.7 * inch, 0.45 * inch, f"{model['organization']} • Generated by AUTO_MINUTES")
        canvas.drawRightString(letter[0] - 0.7 * inch, 0.45 * inch, f"Page {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(str(out_path), pagesize=letter, leftMargin=0.7 * inch, rightMargin=0.7 * inch, topMargin=0.7 * inch, bottomMargin=0.75 * inch)
    doc.build(story, onFirstPage=_draw_chrome, onLaterPages=_draw_chrome)


def _generate_docx(model: dict, out_path: Path, logo_bytes: Optional[bytes]) -> None:
    doc = DocxDocument()
    if logo_bytes:
        try:
            doc.add_picture(io.BytesIO(logo_bytes), width=DocxInches(1.2))
        except Exception:
            pass

    org_p = doc.add_paragraph()
    org_run = org_p.add_run(model["organization"].upper())
    org_run.bold = True
    org_run.font.size = DocxPt(10)
    org_run.font.color.rgb = DocxRGB(79, 70, 229)

    doc.add_heading(model["title"], level=0)
    doc.add_paragraph(
        f"Date: {model['meeting_date']}  |  Type: {model['meeting_type']}  |  Participants: {', '.join(model['participants']) or 'Not specified'}"
    )

    secs = model["sections"]
    if "summary" in secs or not secs:
        doc.add_heading("Meeting Summary", level=1)
        for para in model["summary"].split("\n\n"):
            if para.strip():
                doc.add_paragraph(para.strip())

    if "topics" in secs and model["topics"]:
        doc.add_heading("Key Topics", level=1)
        for t in model["topics"]:
            p = doc.add_paragraph(style="List Bullet")
            r = p.add_run(f"{t.get('topic', '')}: ")
            r.bold = True
            p.add_run(t.get("summary", ""))

    if "decisions" in secs and model["decisions"]:
        doc.add_heading("Decisions", level=1)
        tbl = doc.add_table(rows=1, cols=3)
        tbl.style = "Table Grid"
        hdr = tbl.rows[0].cells
        hdr[0].text, hdr[1].text, hdr[2].text = "Decision", "Owner", "Source"
        for d in model["decisions"]:
            row = tbl.add_row().cells
            row[0].text, row[1].text, row[2].text = d["text"], d["owner"], d["ref"]

    if "action_items" in secs and model["action_items"]:
        doc.add_heading("Action Items", level=1)
        tbl = doc.add_table(rows=1, cols=5)
        tbl.style = "Table Grid"
        hdr = tbl.rows[0].cells
        hdr[0].text, hdr[1].text, hdr[2].text, hdr[3].text, hdr[4].text = "Task", "Owner", "Deadline", "Priority", "Status"
        for a in model["action_items"]:
            row = tbl.add_row().cells
            row[0].text, row[1].text, row[2].text, row[3].text, row[4].text = (
                a["task"], a["owner"], a["deadline"], a["priority"], a["status"]
            )

    if "unresolved_issues" in secs and model["unresolved_issues"]:
        doc.add_heading("Unresolved Issues & Risks", level=1)
        for u in model["unresolved_issues"]:
            doc.add_paragraph(f"[{u['kind']}] {u['text']} ({u['status']})", style="List Bullet")

    if "recommendations" in secs and model["recommendations"]:
        doc.add_heading("Follow-Up Recommendations", level=1)
        for r in model["recommendations"]:
            doc.add_paragraph(f"{r.get('title', '')}: {r.get('rationale', '')}", style="List Bullet")

    doc.save(str(out_path))


def _style_pptx_slide(slide, theme: dict):
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = PptxRGB(*theme["bg"])


def _add_pptx_bullets_slide(prs: Presentation, title: str, items: list[str], theme: dict):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _style_pptx_slide(slide, theme)

    title_box = slide.shapes.add_textbox(PptxInches(0.8), PptxInches(0.55), PptxInches(11.7), PptxInches(0.9))
    tf = title_box.text_frame
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = PptxPt(28)
    p.font.bold = True
    p.font.color.rgb = PptxRGB(*theme["accent"])

    body_box = slide.shapes.add_textbox(PptxInches(0.8), PptxInches(1.6), PptxInches(11.7), PptxInches(5.3))
    btf = body_box.text_frame
    btf.word_wrap = True
    for idx, item in enumerate(items[:8] or ["No items recorded."]):
        bp = btf.paragraphs[0] if idx == 0 else btf.add_paragraph()
        bp.text = f"• {item}"
        bp.font.size = PptxPt(18)
        bp.font.color.rgb = PptxRGB(*theme["text"])
        bp.space_after = PptxPt(10)


def _generate_pptx(model: dict, out_path: Path, logo_bytes: Optional[bytes]) -> None:
    prs = Presentation()
    prs.slide_width = PptxInches(13.333)
    prs.slide_height = PptxInches(7.5)
    theme = model["theme"]

    # Title Slide
    s0 = prs.slides.add_slide(prs.slide_layouts[6])
    _style_pptx_slide(s0, theme)
    if logo_bytes:
        try:
            s0.shapes.add_picture(io.BytesIO(logo_bytes), PptxInches(0.8), PptxInches(0.6), height=PptxInches(0.7))
        except Exception:
            pass

    org_box = s0.shapes.add_textbox(PptxInches(0.8), PptxInches(2.0), PptxInches(11.5), PptxInches(0.6))
    op = org_box.text_frame.paragraphs[0]
    op.text = model["organization"].upper()
    op.font.size = PptxPt(14)
    op.font.bold = True
    op.font.color.rgb = PptxRGB(*theme["accent"])

    t_box = s0.shapes.add_textbox(PptxInches(0.8), PptxInches(2.6), PptxInches(11.5), PptxInches(1.6))
    t_tf = t_box.text_frame
    t_tf.word_wrap = True
    tp = t_tf.paragraphs[0]
    tp.text = model["title"]
    tp.font.size = PptxPt(40)
    tp.font.bold = True
    tp.font.color.rgb = PptxRGB(*theme["text"])

    m_box = s0.shapes.add_textbox(PptxInches(0.8), PptxInches(4.5), PptxInches(11.5), PptxInches(1.0))
    mp = m_box.text_frame.paragraphs[0]
    mp.text = f"Date: {model['meeting_date']}  |  Type: {model['meeting_type']}  |  Participants: {', '.join(model['participants'][:6]) or 'N/A'}"
    mp.font.size = PptxPt(16)
    mp.font.color.rgb = PptxRGB(*theme["muted"])

    # Overview Slide
    summary_lines = [line.strip() for line in model["summary"].split(". ") if line.strip()]
    _add_pptx_bullets_slide(prs, "Executive Overview", summary_lines[:6], theme)

    if model["topics"]:
        _add_pptx_bullets_slide(
            prs,
            "Key Topics Discussed",
            [f"{t.get('topic', '')}: {t.get('summary', '')}" for t in model["topics"]],
            theme,
        )

    if model["decisions"]:
        _add_pptx_bullets_slide(
            prs,
            "Decisions Made",
            [f"{d['text']} (Owner: {d['owner']})" for d in model["decisions"]],
            theme,
        )

    # Action Items Table Slide
    if model["action_items"]:
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        _style_pptx_slide(slide, theme)
        tb = slide.shapes.add_textbox(PptxInches(0.8), PptxInches(0.55), PptxInches(11.7), PptxInches(0.8))
        p = tb.text_frame.paragraphs[0]
        p.text = "Action Items & Ownership"
        p.font.size = PptxPt(28)
        p.font.bold = True
        p.font.color.rgb = PptxRGB(*theme["accent"])

        items = model["action_items"][:7]
        table_shape = slide.shapes.add_table(len(items) + 1, 4, PptxInches(0.8), PptxInches(1.5), PptxInches(11.7), PptxInches(0.6 + 0.65 * len(items)))
        tbl = table_shape.table
        headers = ["Task", "Owner", "Deadline", "Priority"]
        for c, h in enumerate(headers):
            cell = tbl.cell(0, c)
            cell.fill.solid()
            cell.fill.fore_color.rgb = PptxRGB(*theme["accent"])
            cp = cell.text_frame.paragraphs[0]
            cp.text = h
            cp.font.bold = True
            cp.font.size = PptxPt(14)
            cp.font.color.rgb = PptxRGB(255, 255, 255)
        for r_idx, a in enumerate(items, start=1):
            vals = [a["task"][:95], a["owner"], a["deadline"], a["priority"]]
            for c, val in enumerate(vals):
                cell = tbl.cell(r_idx, c)
                cell.fill.solid()
                cell.fill.fore_color.rgb = PptxRGB(*theme["card"])
                cp = cell.text_frame.paragraphs[0]
                cp.text = val
                cp.font.size = PptxPt(13)
                cp.font.color.rgb = PptxRGB(*theme["text"])

    next_steps = [f"{r.get('title', '')}: {r.get('rationale', '')}" for r in model["recommendations"]]
    next_steps.extend(f"Open: {u['text']}" for u in model["unresolved_issues"][:3])
    if next_steps:
        _add_pptx_bullets_slide(prs, "Next Steps & Open Issues", next_steps, theme)

    prs.save(str(out_path))


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    curr: list[str] = []
    for w in words:
        test = " ".join([*curr, w])
        bbox = draw.textbbox((0, 0), test, font=font)
        if bbox[2] - bbox[0] <= max_width or not curr:
            curr.append(w)
        else:
            lines.append(" ".join(curr))
            curr = [w]
    if curr:
        lines.append(" ".join(curr))
    return lines


def _generate_video_recap(model: dict, out_path: Path, audio_path: Optional[Path]) -> None:
    """Render branded 1280x720 slides with Pillow and encode MP4 via FFmpeg."""
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    work_dir = out_path.parent / f"vid_{uuid4().hex[:8]}"
    work_dir.mkdir(parents=True, exist_ok=True)
    theme = model["theme"]

    try:
        font_title = ImageFont.truetype("arial.ttf", 44)
        font_heading = ImageFont.truetype("arial.ttf", 34)
        font_body = ImageFont.truetype("arial.ttf", 24)
        font_small = ImageFont.truetype("arial.ttf", 18)
    except Exception:
        font_title = ImageFont.load_default()
        font_heading = font_title
        font_body = font_title
        font_small = font_title

    slides_data = [
        (model["title"], [f"Organization: {model['organization']}", f"Date: {model['meeting_date']}", f"Participants: {', '.join(model['participants'][:5]) or 'Team'}"]),
        ("Meeting Summary", [s.strip() for s in model["summary"].split(". ")[:4] if s.strip()]),
        ("Key Decisions", [f"{d['text']} ({d['owner']})" for d in model["decisions"][:4]] or ["No formal decisions recorded."]),
        ("Action Items", [f"[{a['priority']}] {a['task']} — {a['owner']} ({a['deadline']})" for a in model["action_items"][:5]] or ["No action items assigned."]),
        ("Next Steps", [f"{r.get('title', '')}: {r.get('rationale', '')}" for r in model["recommendations"][:4]] or ["Review meeting workspace for full details."]),
    ]

    slide_paths: list[Path] = []
    for idx, (heading, bullets) in enumerate(slides_data):
        img = Image.new("RGB", (1280, 720), theme["bg"])
        draw = ImageDraw.Draw(img)
        draw.rectangle([(0, 0), (1280, 8)], fill=theme["accent"])
        draw.rounded_rectangle([(60, 56), (1220, 660)], radius=24, fill=theme["card"])
        draw.text((100, 86), f"AUTO_MINUTES • {model['organization']}".upper(), fill=theme["muted"], font=font_small)
        draw.text((100, 128), heading[:65], fill=theme["text"] if idx > 0 else theme["accent"], font=font_title if idx == 0 else font_heading)

        y = 215
        for b in bullets:
            for line in _wrap_text(draw, f"• {b}", font_body, 1060):
                if y > 590:
                    break
                draw.text((100, y), line, fill=theme["text"], font=font_body)
                y += 36
            y += 12

        draw.text((100, 616), f"Slide {idx + 1} of {len(slides_data)}", fill=theme["muted"], font=font_small)
        sp = work_dir / f"slide_{idx:02d}.png"
        img.save(sp, format="PNG")
        slide_paths.append(sp)

    concat_file = work_dir / "slides.txt"
    sec_per_slide = 4.0
    lines = []
    for sp in slide_paths:
        lines.append(f"file '{sp.as_posix()}'")
        lines.append(f"duration {sec_per_slide}")
    lines.append(f"file '{slide_paths[-1].as_posix()}'")
    concat_file.write_text("\n".join(lines), encoding="utf-8")

    cmd = [ffmpeg_exe, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file)]
    if audio_path and audio_path.exists():
        cmd.extend(["-i", str(audio_path), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(out_path)])
    else:
        cmd.extend(["-vf", "fps=24,format=yuv420p", "-c:v", "libx264", str(out_path)])

    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if proc.returncode != 0:
        # Fallback codec if libx264 unavailable in ffmpeg build
        fallback_cmd = [ffmpeg_exe, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file), "-vf", "fps=24,format=yuv420p", "-c:v", "mpeg4", str(out_path)]
        proc2 = subprocess.run(fallback_cmd, capture_output=True, text=True, timeout=180)
        if proc2.returncode != 0:
            raise RuntimeError(f"FFmpeg video encoding failed: {proc2.stderr[-400:]}")

    for p in work_dir.glob("*"):
        p.unlink(missing_ok=True)
    work_dir.rmdir()


def generate_meeting_output(meeting: Meeting, user_id: str, req: OutputGenerateRequest) -> GeneratedOutput:
    """Generate a real downloadable output file from structured meeting intelligence."""
    settings = get_settings()
    out_dir = settings.outputs_path / meeting.id
    out_dir.mkdir(parents=True, exist_ok=True)

    model = build_report_model(meeting, req)
    preview_text = render_preview_text(model)
    logo_bytes = _decode_logo_bytes(req.logo_data_url)

    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", model["title"]).strip("_")[:48] or "meeting"
    file_id = uuid4().hex[:8]
    fmt = req.output_format

    mime_map = {
        "pdf": "application/pdf",
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "txt": "text/plain; charset=utf-8",
        "wav": "audio/wav",
        "mp3": "audio/mpeg",
        "mp4": "video/mp4",
    }

    filename = f"{slug}_{req.report_type}_{file_id}.{fmt}"
    out_path = out_dir / filename

    if fmt == "pdf":
        _generate_pdf(model, out_path, logo_bytes)
    elif fmt == "docx":
        _generate_docx(model, out_path, logo_bytes)
    elif fmt == "pptx":
        _generate_pptx(model, out_path, logo_bytes)
    elif fmt == "txt":
        out_path.write_text(preview_text, encoding="utf-8")
    elif fmt in {"wav", "mp3"}:
        narration = (
            f"Meeting summary for {model['title']} from {model['organization']}. "
            f"{model['summary']} "
            + ("Key decisions: " + "; ".join(d["text"] for d in model["decisions"][:4]) + ". " if model["decisions"] else "")
            + ("Action items: " + "; ".join(f"{a['task']} assigned to {a['owner']}" for a in model["action_items"][:5]) if model["action_items"] else "")
        )
        wav_bytes, _ = generate_speech_wav_bytes(narration)
        if fmt == "wav":
            out_path.write_bytes(wav_bytes)
        else:
            tmp_wav = out_dir / f"tmp_{file_id}.wav"
            tmp_wav.write_bytes(wav_bytes)
            ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
            proc = subprocess.run([ffmpeg_exe, "-y", "-i", str(tmp_wav), "-c:a", "libmp3lame", str(out_path)], capture_output=True, text=True, timeout=120)
            tmp_wav.unlink(missing_ok=True)
            if proc.returncode != 0:
                raise RuntimeError(f"Audio MP3 transcode failed: {proc.stderr[-300:]}")
    elif fmt == "mp4":
        narration_wav: Optional[Path] = None
        try:
            narration = f"Video recap for {model['title']}. {model['summary']}"
            wav_bytes, _ = generate_speech_wav_bytes(narration)
            narration_wav = out_dir / f"narration_{file_id}.wav"
            narration_wav.write_bytes(wav_bytes)
        except Exception as exc:
            logger.info("Video recap proceeding without TTS narration (%s)", exc)
            narration_wav = None

        try:
            _generate_video_recap(model, out_path, narration_wav)
        finally:
            if narration_wav and narration_wav.exists():
                narration_wav.unlink(missing_ok=True)
    else:
        raise ValueError(f"Unsupported output format: {fmt}")

    size_bytes = out_path.stat().st_size if out_path.exists() else 0
    return GeneratedOutput(
        meeting_id=meeting.id,
        user_id=user_id,
        report_type=req.report_type,
        output_format=fmt,
        title=model["title"],
        organization_name=model["organization"],
        template=req.template,
        theme=req.theme,
        language=model["language"],
        file_path=str(out_path),
        filename=filename,
        mime_type=mime_map.get(fmt, "application/octet-stream"),
        size_bytes=size_bytes,
        preview_text=preview_text,
    )
