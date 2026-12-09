from pathlib import Path
from uuid import uuid4
from fastapi import HTTPException, UploadFile, status
from app.core.config import get_settings


EXTENSION_CATEGORY_MAP: dict[str, str] = {
    ".mp3": "audio",
    ".wav": "audio",
    ".m4a": "audio",
    ".ogg": "audio",
    ".flac": "audio",
    ".aac": "audio",
    ".mp4": "video",
    ".mov": "video",
    ".mkv": "video",
    ".avi": "video",
    ".webm": "video",
    ".pdf": "pdf",
    ".docx": "docx",
    ".pptx": "pptx",
    ".jpg": "image",
    ".jpeg": "image",
    ".png": "image",
    ".webp": "image",
    ".txt": "text",
    ".md": "text",
    ".srt": "text",
    ".vtt": "text",
}

SUPPORTED_EXTENSIONS = set(EXTENSION_CATEGORY_MAP.keys())


def classify_extension(filename: str, content_type: str = "") -> tuple[str, str]:
    """Validate extension and return (extension, category)."""
    ext = Path(filename or "").suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{ext or 'unknown'}'. Supported formats: {', '.join(sorted(SUPPORTED_EXTENSIONS))}",
        )
    category = EXTENSION_CATEGORY_MAP[ext]
    if ext == ".webm" and content_type.startswith("audio/"):
        category = "audio"
    return ext, category


async def save_upload_file(upload: UploadFile, meeting_id: str) -> dict:
    """Stream an uploaded file into private storage with size and type validation."""
    settings = get_settings()
    original_name = Path(upload.filename or "upload.bin").name
    ext, category = classify_extension(original_name, upload.content_type or "")

    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    meeting_dir = settings.uploads_path / meeting_id
    meeting_dir.mkdir(parents=True, exist_ok=True)

    stored_name = f"{uuid4()}{ext}"
    dest = meeting_dir / stored_name

    total_bytes = 0
    chunk_size = 1024 * 1024
    try:
        with dest.open("wb") as out_f:
            while True:
                chunk = await upload.read(chunk_size)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"File '{original_name}' exceeds maximum size of {settings.max_upload_size_mb} MB",
                    )
                out_f.write(chunk)
    except HTTPException:
        if dest.exists():
            dest.unlink(missing_ok=True)
        raise

    if total_bytes == 0:
        dest.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Uploaded file '{original_name}' is empty",
        )

    return {
        "original_filename": original_name,
        "stored_filename": stored_name,
        "storage_path": str(dest),
        "mime_type": upload.content_type or "application/octet-stream",
        "file_extension": ext,
        "file_category": category,
        "size_bytes": total_bytes,
    }


def safe_delete_path(path_str: str) -> None:
    """Safely delete a file if it resides inside the configured storage root."""
    if not path_str:
        return
    settings = get_settings()
    try:
        target = Path(path_str).resolve()
        root = settings.storage_path.resolve()
        if root in target.parents and target.exists():
            target.unlink(missing_ok=True)
    except OSError:
        pass
