from dataclasses import dataclass, field
import io
import logging
from pathlib import Path
import re
import subprocess
from typing import Optional
from google.genai import types
import imageio_ffmpeg
from mutagen import File as MutagenFile
import pdfplumber
from PIL import Image
from pydantic import BaseModel, Field
from pypdf import PdfReader
import pypdfium2 as pdfium
from docx import Document as DocxDocument
from pptx import Presentation

from app.core.config import get_settings
from app.services.gemini_client import generate_structured, generate_text, upload_and_wait_file

logger = logging.getLogger(__name__)

INLINE_MEDIA_LIMIT_BYTES = 16 * 1024 * 1024


@dataclass
class ExtractedSegmentData:
    source_file_id: Optional[str]
    content_type: str
    extracted_text: str
    speaker: Optional[str] = None
    timestamp: Optional[str] = None
    start_seconds: Optional[float] = None
    end_seconds: Optional[float] = None
    page_or_slide_number: Optional[int] = None
    source_location: str = ""
    extraction_confidence: float = 1.0


@dataclass
class FileExtractionResult:
    segments: list[ExtractedSegmentData] = field(default_factory=list)
    duration_seconds: float = 0.0
    page_count: int = 0
    metadata: dict = field(default_factory=dict)


class TranscriptSegmentLLM(BaseModel):
    speaker: str = Field(default="Speaker 1")
    start_time: str = Field(default="00:00")
    end_time: str = Field(default="00:00")
    start_seconds: float = Field(default=0.0)
    end_seconds: float = Field(default=0.0)
    text: str
    confidence: float = Field(default=0.9, ge=0, le=1)


class AudioTranscriptLLM(BaseModel):
    detected_language: str = Field(default="English")
    duration_seconds_estimate: float = Field(default=0.0)
    segments: list[TranscriptSegmentLLM] = Field(default_factory=list)


def _format_seconds(sec: float) -> str:
    total = max(0, int(round(sec)))
    hrs, rem = divmod(total, 3600)
    mins, secs = divmod(rem, 60)
    if hrs > 0:
        return f"{hrs:02d}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


def _probe_media_duration_ffmpeg(path: Path) -> float:
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    proc = subprocess.run(
        [ffmpeg_exe, "-i", str(path)],
        capture_output=True,
        text=True,
        timeout=30,
    )
    match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr or "")
    if not match:
        return 0.0
    hrs, mins, secs = int(match.group(1)), int(match.group(2)), float(match.group(3))
    return hrs * 3600 + mins * 60 + secs


def _make_media_part(file_path: Path, mime_type: str):
    size = file_path.stat().st_size
    if size <= INLINE_MEDIA_LIMIT_BYTES:
        return types.Part.from_bytes(data=file_path.read_bytes(), mime_type=mime_type), None
    uploaded = upload_and_wait_file(str(file_path), mime_type)
    return uploaded, uploaded


def _transcribe_audio_file(
    file_path: Path,
    mime_type: str,
    file_id: str,
    filename: str,
    language_hint: str,
    content_type: str = "audio_transcript",
) -> tuple[list[ExtractedSegmentData], float, dict]:
    duration = 0.0
    try:
        meta = MutagenFile(str(file_path))
        if meta and getattr(meta, "info", None) and getattr(meta.info, "length", None):
            duration = float(meta.info.length)
    except Exception:
        pass
    if duration <= 0:
        duration = _probe_media_duration_ffmpeg(file_path)

    media_part, uploaded_ref = _make_media_part(file_path, mime_type)
    prompt = (
        f"Transcribe this meeting audio verbatim in {language_hint} (or the spoken language). "
        "Identify distinct speakers consistently (e.g., Speaker 1, Speaker 2, or actual names if spoken). "
        "Produce chronological segments with accurate MM:SS or HH:MM:SS timestamps and start/end seconds. "
        "Do not invent words not spoken."
    )
    try:
        parsed = generate_structured(
            contents=[prompt, media_part],
            schema_cls=AudioTranscriptLLM,
            model=get_settings().gemini_transcription_model,
            temperature=0.1,
        )
    finally:
        if uploaded_ref is not None:
            try:
                from app.services.gemini_client import get_genai_client

                get_genai_client().files.delete(name=uploaded_ref.name)
            except Exception:
                pass

    if duration <= 0 and parsed.duration_seconds_estimate > 0:
        duration = parsed.duration_seconds_estimate

    segments: list[ExtractedSegmentData] = []
    for seg in parsed.segments:
        if not seg.text.strip():
            continue
        ts = seg.start_time or _format_seconds(seg.start_seconds)
        segments.append(
            ExtractedSegmentData(
                source_file_id=file_id,
                content_type=content_type,
                extracted_text=seg.text.strip(),
                speaker=seg.speaker.strip() or "Speaker 1",
                timestamp=ts,
                start_seconds=seg.start_seconds,
                end_seconds=seg.end_seconds,
                source_location=f"{filename} @ {ts}",
                extraction_confidence=seg.confidence,
            )
        )

    return segments, duration, {"detected_language": parsed.detected_language}


def extract_audio(file_path: Path, mime_type: str, file_id: str, filename: str, language: str) -> FileExtractionResult:
    ext_mime = mime_type if mime_type and mime_type != "application/octet-stream" else {
        ".mp3": "audio/mpeg",
        ".wav": "audio/wav",
        ".m4a": "audio/mp4",
        ".ogg": "audio/ogg",
        ".flac": "audio/flac",
        ".aac": "audio/aac",
        ".webm": "audio/webm",
    }.get(file_path.suffix.lower(), "audio/mpeg")

    segments, duration, meta = _transcribe_audio_file(
        file_path, ext_mime, file_id, filename, language, content_type="audio_transcript"
    )
    return FileExtractionResult(segments=segments, duration_seconds=duration, metadata=meta)


def extract_video(file_path: Path, mime_type: str, file_id: str, filename: str, language: str) -> FileExtractionResult:
    settings = get_settings()
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    duration = _probe_media_duration_ffmpeg(file_path)

    work_dir = settings.temp_path / file_id
    work_dir.mkdir(parents=True, exist_ok=True)
    extracted_audio_path = work_dir / "audio.mp3"

    segments: list[ExtractedSegmentData] = []
    meta: dict = {"has_audio": False, "keyframes_analyzed": 0}

    # 1. Extract audio track using FFmpeg
    audio_proc = subprocess.run(
        [ffmpeg_exe, "-y", "-i", str(file_path), "-vn", "-acodec", "libmp3lame", "-ar", "16000", "-ac", "1", str(extracted_audio_path)],
        capture_output=True,
        text=True,
        timeout=180,
    )
    if audio_proc.returncode == 0 and extracted_audio_path.exists() and extracted_audio_path.stat().st_size > 1000:
        meta["has_audio"] = True
        audio_segs, audio_dur, audio_meta = _transcribe_audio_file(
            extracted_audio_path, "audio/mpeg", file_id, filename, language, content_type="video_audio"
        )
        segments.extend(audio_segs)
        if duration <= 0:
            duration = audio_dur
        meta.update(audio_meta)

    # 2. Sample up to 6 representative keyframes using FFmpeg for slide/screen OCR
    sample_count = 6
    step = max(duration / sample_count, 5.0) if duration > 0 else 10.0
    frame_pattern = str(work_dir / "frame_%02d.jpg")
    subprocess.run(
        [
            ffmpeg_exe,
            "-y",
            "-i",
            str(file_path),
            "-vf",
            f"fps=1/{step:.2f},scale=1280:-1",
            "-frames:v",
            str(sample_count),
            frame_pattern,
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )

    frame_files = sorted(work_dir.glob("frame_*.jpg"))
    for idx, frame_path in enumerate(frame_files):
        ts_sec = idx * step
        ts_str = _format_seconds(ts_sec)
        try:
            img_bytes = frame_path.read_bytes()
            visual_text = generate_text(
                contents=[
                    "Extract any visible text (slides, whiteboard, charts, titles, action items) and briefly describe key visual meeting context in 1-3 concise sentences. If nothing meaningful or readable is shown, return 'NO_TEXT'.",
                    types.Part.from_bytes(data=img_bytes, mime_type="image/jpeg"),
                ],
                temperature=0.1,
            )
            if visual_text and "NO_TEXT" not in visual_text.upper():
                segments.append(
                    ExtractedSegmentData(
                        source_file_id=file_id,
                        content_type="video_frame",
                        extracted_text=f"[Visual Frame] {visual_text}",
                        speaker="Visual Slide/Screen",
                        timestamp=ts_str,
                        start_seconds=ts_sec,
                        end_seconds=ts_sec + step,
                        source_location=f"{filename} @ {ts_str} (Frame {idx + 1})",
                        extraction_confidence=0.85,
                    )
                )
                meta["keyframes_analyzed"] += 1
        except Exception as exc:
            logger.warning("Keyframe OCR failed for %s frame %s: %s", filename, idx + 1, exc)

    # Clean up temp artifacts
    for p in work_dir.glob("*"):
        p.unlink(missing_ok=True)
    work_dir.rmdir()

    segments.sort(key=lambda s: (s.start_seconds or 0.0))
    return FileExtractionResult(segments=segments, duration_seconds=duration, metadata=meta)


def extract_pdf(file_path: Path, file_id: str, filename: str) -> FileExtractionResult:
    reader = PdfReader(str(file_path))
    page_count = len(reader.pages)
    segments: list[ExtractedSegmentData] = []
    ocr_pages = 0

    with pdfplumber.open(str(file_path)) as plumber_pdf:
        pdf_doc = None
        for idx, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            tables_text_parts: list[str] = []
            try:
                tables = plumber_pdf.pages[idx - 1].extract_tables() or []
                for tbl in tables:
                    rows = [" | ".join((cell or "").strip() for cell in row) for row in tbl if any(row)]
                    if rows:
                        tables_text_parts.append("\n".join(rows))
            except Exception:
                pass

            combined = text
            if tables_text_parts:
                combined = f"{combined}\n\n[Tables]\n" + "\n\n".join(tables_text_parts) if combined else "[Tables]\n" + "\n\n".join(tables_text_parts)

            if len(combined.strip()) >= 30:
                segments.append(
                    ExtractedSegmentData(
                        source_file_id=file_id,
                        content_type="pdf_text",
                        extracted_text=combined.strip(),
                        page_or_slide_number=idx,
                        source_location=f"{filename} (Page {idx})",
                        extraction_confidence=0.98,
                    )
                )
            else:
                # Scanned page fallback: render with pypdfium2 and run Gemini Vision OCR
                try:
                    if pdf_doc is None:
                        pdf_doc = pdfium.PdfDocument(str(file_path))
                    bitmap = pdf_doc[idx - 1].render(scale=2.0)
                    pil_image = bitmap.to_pil()
                    buf = io.BytesIO()
                    pil_image.save(buf, format="PNG")
                    ocr_text = generate_text(
                        contents=[
                            "Perform accurate OCR on this document page. Transcribe all text, headings, bullet points, and tables faithfully without inventing content.",
                            types.Part.from_bytes(data=buf.getvalue(), mime_type="image/png"),
                        ],
                        temperature=0.0,
                    )
                    if ocr_text.strip():
                        ocr_pages += 1
                        segments.append(
                            ExtractedSegmentData(
                                source_file_id=file_id,
                                content_type="pdf_ocr",
                                extracted_text=ocr_text.strip(),
                                page_or_slide_number=idx,
                                source_location=f"{filename} (Page {idx}, OCR)",
                                extraction_confidence=0.88,
                            )
                        )
                except Exception as exc:
                    logger.warning("PDF OCR failed for %s page %s: %s", filename, idx, exc)

        if pdf_doc is not None:
            pdf_doc.close()

    return FileExtractionResult(
        segments=segments,
        page_count=page_count,
        metadata={"page_count": page_count, "ocr_pages": ocr_pages},
    )


def extract_docx(file_path: Path, file_id: str, filename: str) -> FileExtractionResult:
    doc = DocxDocument(str(file_path))
    blocks: list[str] = []

    for para in doc.paragraphs:
        txt = para.text.strip()
        if txt:
            style_name = (para.style.name or "").lower() if para.style else ""
            if "heading" in style_name:
                blocks.append(f"## {txt}")
            else:
                blocks.append(txt)

    for t_idx, table in enumerate(doc.tables, start=1):
        rows = []
        for row in table.rows:
            cells = [cell.text.strip().replace("\n", " ") for cell in row.cells]
            if any(cells):
                rows.append(" | ".join(cells))
        if rows:
            blocks.append(f"[Table {t_idx}]\n" + "\n".join(rows))

    full_text = "\n\n".join(blocks).strip()
    segments: list[ExtractedSegmentData] = []
    if full_text:
        segments.append(
            ExtractedSegmentData(
                source_file_id=file_id,
                content_type="docx_text",
                extracted_text=full_text,
                page_or_slide_number=1,
                source_location=f"{filename} (Word Document)",
                extraction_confidence=0.99,
            )
        )
    return FileExtractionResult(
        segments=segments,
        page_count=1,
        metadata={"paragraphs": len(doc.paragraphs), "tables": len(doc.tables)},
    )


def extract_pptx(file_path: Path, file_id: str, filename: str) -> FileExtractionResult:
    prs = Presentation(str(file_path))
    segments: list[ExtractedSegmentData] = []

    for idx, slide in enumerate(prs.slides, start=1):
        parts: list[str] = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                text = "\n".join(p.text.strip() for p in shape.text_frame.paragraphs if p.text.strip())
                if text:
                    parts.append(text)
            if shape.has_table:
                rows = []
                for row in shape.table.rows:
                    cells = [cell.text.strip().replace("\n", " ") for cell in row.cells]
                    if any(cells):
                        rows.append(" | ".join(cells))
                if rows:
                    parts.append("[Slide Table]\n" + "\n".join(rows))

        if parts:
            segments.append(
                ExtractedSegmentData(
                    source_file_id=file_id,
                    content_type="pptx_slide",
                    extracted_text="\n".join(parts),
                    page_or_slide_number=idx,
                    source_location=f"{filename} (Slide {idx})",
                    extraction_confidence=0.99,
                )
            )

        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            notes = slide.notes_slide.notes_text_frame.text.strip()
            if notes:
                segments.append(
                    ExtractedSegmentData(
                        source_file_id=file_id,
                        content_type="pptx_notes",
                        extracted_text=f"[Speaker Notes] {notes}",
                        page_or_slide_number=idx,
                        source_location=f"{filename} (Slide {idx} Notes)",
                        extraction_confidence=0.99,
                    )
                )

    return FileExtractionResult(
        segments=segments,
        page_count=len(prs.slides),
        metadata={"slide_count": len(prs.slides)},
    )


def extract_image(file_path: Path, mime_type: str, file_id: str, filename: str) -> FileExtractionResult:
    with Image.open(file_path) as img:
        width, height = img.size
        img_format = img.format or "PNG"
        buf = io.BytesIO()
        rgb = img.convert("RGB") if img.mode not in ("RGB", "L") else img
        rgb.save(buf, format="PNG")

    text = generate_text(
        contents=[
            "Extract all handwritten or printed text, diagram labels, tables, and key points visible in this meeting image or whiteboard photo. Preserve structure clearly without inventing details.",
            types.Part.from_bytes(data=buf.getvalue(), mime_type="image/png"),
        ],
        temperature=0.1,
    )
    segments: list[ExtractedSegmentData] = []
    if text:
        segments.append(
            ExtractedSegmentData(
                source_file_id=file_id,
                content_type="image_ocr",
                extracted_text=text,
                page_or_slide_number=1,
                source_location=f"{filename} (Image {width}x{height})",
                extraction_confidence=0.9,
            )
        )
    return FileExtractionResult(
        segments=segments,
        page_count=1,
        metadata={"width": width, "height": height, "format": img_format},
    )


def extract_text_file(file_path: Path, file_id: Optional[str], filename: str) -> FileExtractionResult:
    raw = file_path.read_text(encoding="utf-8", errors="replace")
    segments = parse_transcript_text_into_segments(raw, file_id=file_id, source_name=filename)
    return FileExtractionResult(segments=segments, page_count=1, metadata={"chars": len(raw)})


def parse_transcript_text_into_segments(
    raw_text: str,
    *,
    file_id: Optional[str] = None,
    source_name: str = "Transcript",
) -> list[ExtractedSegmentData]:
    """Parse plain text, speaker-prefixed lines, or SRT/VTT captions into ContentSegments."""
    lines = [ln.rstrip() for ln in (raw_text or "").splitlines()]
    segments: list[ExtractedSegmentData] = []
    speaker_re = re.compile(r"^(?:\[(\d{1,2}:\d{2}(?::\d{2})?)\]\s*)?([A-Za-z][A-Za-z0-9 ._-]{1,40}):\s+(.+)$")
    ts_only_re = re.compile(r"^\[(\d{1,2}:\d{2}(?::\d{2})?)\]\s+(.+)$")

    buffer: list[str] = []
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.upper() == "WEBVTT" or re.fullmatch(r"\d+", stripped):
            continue
        if "-->" in stripped:
            continue

        m_sp = speaker_re.match(stripped)
        if m_sp:
            if buffer:
                segments.append(
                    ExtractedSegmentData(
                        source_file_id=file_id,
                        content_type="text",
                        extracted_text=" ".join(buffer),
                        source_location=source_name,
                        extraction_confidence=1.0,
                    )
                )
                buffer.clear()
            ts, speaker, content = m_sp.group(1), m_sp.group(2).strip(), m_sp.group(3).strip()
            segments.append(
                ExtractedSegmentData(
                    source_file_id=file_id,
                    content_type="text",
                    extracted_text=content,
                    speaker=speaker,
                    timestamp=ts,
                    source_location=f"{source_name}{f' @ {ts}' if ts else ''}",
                    extraction_confidence=1.0,
                )
            )
            continue

        m_ts = ts_only_re.match(stripped)
        if m_ts:
            if buffer:
                segments.append(
                    ExtractedSegmentData(
                        source_file_id=file_id,
                        content_type="text",
                        extracted_text=" ".join(buffer),
                        source_location=source_name,
                        extraction_confidence=1.0,
                    )
                )
                buffer.clear()
            ts, content = m_ts.group(1), m_ts.group(2).strip()
            segments.append(
                ExtractedSegmentData(
                    source_file_id=file_id,
                    content_type="text",
                    extracted_text=content,
                    timestamp=ts,
                    source_location=f"{source_name} @ {ts}",
                    extraction_confidence=1.0,
                )
            )
            continue

        buffer.append(stripped)

    if buffer:
        segments.append(
            ExtractedSegmentData(
                source_file_id=file_id,
                content_type="text",
                extracted_text="\n".join(buffer),
                source_location=source_name,
                extraction_confidence=1.0,
            )
        )

    return segments


def extract_file_content(
    file_path: Path,
    category: str,
    mime_type: str,
    file_id: str,
    filename: str,
    language: str = "English",
) -> FileExtractionResult:
    """Dispatch extraction by validated file category."""
    if category == "audio":
        return extract_audio(file_path, mime_type, file_id, filename, language)
    if category == "video":
        return extract_video(file_path, mime_type, file_id, filename, language)
    if category == "pdf":
        return extract_pdf(file_path, file_id, filename)
    if category == "docx":
        return extract_docx(file_path, file_id, filename)
    if category == "pptx":
        return extract_pptx(file_path, file_id, filename)
    if category == "image":
        return extract_image(file_path, mime_type, file_id, filename)
    return extract_text_file(file_path, file_id, filename)


def format_unified_transcript(segments: list[ExtractedSegmentData]) -> str:
    """Build a human-readable, attribution-preserving unified transcript across all files."""
    lines: list[str] = []
    for seg in segments:
        prefix_parts: list[str] = []
        if seg.timestamp:
            prefix_parts.append(f"[{seg.timestamp}]")
        elif seg.source_location:
            prefix_parts.append(f"[{seg.source_location}]")
        if seg.speaker:
            prefix_parts.append(f"{seg.speaker}:")
        prefix = " ".join(prefix_parts)
        lines.append(f"{prefix} {seg.extracted_text}".strip() if prefix else seg.extracted_text)
    return "\n".join(lines).strip()
