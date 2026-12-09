from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.meeting import GeneratedOutput
from app.models.user import User
from app.schemas.output import GeneratedOutputOut, OutputGenerateRequest
from app.services.access import verify_meeting_access
from app.services.outputs import build_report_model, generate_meeting_output, render_preview_text
from app.services.storage import safe_delete_path

router = APIRouter(prefix="/api/outputs", tags=["outputs"])


def _to_output_out(o: GeneratedOutput) -> GeneratedOutputOut:
    return GeneratedOutputOut(
        id=o.id,
        meeting_id=o.meeting_id,
        report_type=o.report_type,
        output_format=o.output_format,
        title=o.title,
        organization_name=o.organization_name,
        template=o.template,
        theme=o.theme,
        language=o.language,
        filename=o.filename,
        mime_type=o.mime_type,
        size_bytes=o.size_bytes,
        preview_text=o.preview_text,
        created_at=o.created_at,
    )


@router.get("/meetings/{meeting_id}", response_model=list[GeneratedOutputOut])
def list_meeting_outputs(
    meeting_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = verify_meeting_access(db, meeting_id, current_user)
    rows = db.scalars(
        select(GeneratedOutput)
        .where(GeneratedOutput.meeting_id == meeting.id)
        .order_by(GeneratedOutput.created_at.desc())
    ).all()
    return [_to_output_out(r) for r in rows]


@router.post("/meetings/{meeting_id}/preview")
def preview_output(
    meeting_id: str,
    payload: OutputGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = verify_meeting_access(db, meeting_id, current_user)
    model = build_report_model(meeting, payload)
    return {
        "title": model["title"],
        "organization": model["organization"],
        "preview_text": render_preview_text(model),
        "sections_count": len(model["sections"]),
        "decisions_count": len(model["decisions"]),
        "action_items_count": len(model["action_items"]),
    }


@router.post("/meetings/{meeting_id}/generate", response_model=GeneratedOutputOut, status_code=status.HTTP_201_CREATED)
def generate_output(
    meeting_id: str,
    payload: OutputGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = verify_meeting_access(db, meeting_id, current_user)
    if not meeting.summary and not meeting.normalized_transcript and not meeting.action_items:
        raise HTTPException(
            status_code=400,
            detail="Meeting has no processed intelligence yet. Process the meeting first.",
        )

    try:
        out_record = generate_meeting_output(meeting, current_user.id, payload)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Output generation failed: {exc}") from exc

    db.add(out_record)
    db.commit()
    db.refresh(out_record)
    return _to_output_out(out_record)


@router.get("/{output_id}/download")
def download_output(
    output_id: str,
    inline: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    out_record = db.get(GeneratedOutput, output_id)
    if not out_record:
        raise HTTPException(status_code=404, detail="Generated output not found")
    verify_meeting_access(db, out_record.meeting_id, current_user)

    file_path = Path(out_record.file_path)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Output file missing from storage")

    disposition = "inline" if inline else "attachment"
    return FileResponse(
        path=str(file_path),
        media_type=out_record.mime_type,
        filename=out_record.filename,
        headers={"Content-Disposition": f'{disposition}; filename="{out_record.filename}"'},
    )


@router.delete("/{output_id}", status_code=204)
def delete_output(
    output_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    out_record = db.get(GeneratedOutput, output_id)
    if not out_record:
        raise HTTPException(status_code=404, detail="Generated output not found")
    verify_meeting_access(db, out_record.meeting_id, current_user)
    safe_delete_path(out_record.file_path)
    db.delete(out_record)
    db.commit()
