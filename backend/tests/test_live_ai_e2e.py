import os
from pathlib import Path
import shutil
import sys
import time

from docx import Document as DocxDocument
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

TEST_DB = BACKEND_DIR / "test_live_e2e.db"
TEST_STORAGE = BACKEND_DIR / "test_live_storage"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["STORAGE_DIR"] = str(TEST_STORAGE)

from app.core.config import get_settings  # noqa: E402
get_settings.cache_clear()

from app.db.session import get_engine, init_db  # noqa: E402
from app.main import app  # noqa: E402


def _create_whiteboard_png(path: Path) -> None:
    img = Image.new("RGB", (900, 360), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 28)
    except Exception:
        font = ImageFont.load_default()
    draw.text((40, 40), "WHITEBOARD NOTES - Q4 SECURITY", fill=(15, 23, 42), font=font)
    draw.text((40, 110), "1. Rotate API keys by December 20", fill=(15, 23, 42), font=font)
    draw.text((40, 170), "2. Owner: Priya for penetration test", fill=(15, 23, 42), font=font)
    img.save(str(path), format="PNG")


def _create_docx(path: Path) -> None:
    doc = DocxDocument()
    doc.add_heading("Architecture Review", level=1)
    doc.add_paragraph("Decision: Adopt PostgreSQL read replicas for analytics queries.")
    doc.save(str(path))


def test_full_live_ai_multimodal_workflow(tmp_path: Path):
    settings = get_settings()
    if not settings.gemini_api_key or settings.gemini_api_key == "your_key_here":
        raise RuntimeError("GEMINI_API_KEY not configured")

    if TEST_DB.exists():
        TEST_DB.unlink()
    init_db()

    try:
        with TestClient(app) as client:
            # 1. Register & authenticate
            reg = client.post(
                "/api/auth/register",
                json={
                    "full_name": "E2E Tester",
                    "email": "e2e@example.com",
                    "password": "StrongPassword123",
                    "organization": "E2E Labs",
                },
            )
            assert reg.status_code == 201
            token = reg.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}

            # 2. Create meeting with transcript
            m = client.post(
                "/api/meetings",
                headers=headers,
                json={
                    "title": "Q4 Security & Architecture Sync",
                    "meeting_type": "Sprint Planning",
                    "transcript_text": (
                        "Sarah: Welcome everyone. We agreed to launch the encrypted vault on January 15th.\n"
                        "Tom: I will update the deployment runbook by Friday.\n"
                        "Sarah: What about the legacy webhook rate limits? That is still unresolved.\n"
                        "Tom: Also, there is a risk that the staging database migration takes longer than 2 hours."
                    ),
                },
            )
            assert m.status_code == 201
            mid = m.json()["id"]

            # 3. Upload whiteboard PNG (Vision OCR) + DOCX
            png_path = tmp_path / "whiteboard.png"
            docx_path = tmp_path / "arch.docx"
            _create_whiteboard_png(png_path)
            _create_docx(docx_path)

            up = client.post(
                f"/api/meetings/{mid}/files",
                headers=headers,
                files=[
                    ("files", ("whiteboard.png", png_path.read_bytes(), "image/png")),
                    ("files", ("arch.docx", docx_path.read_bytes(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")),
                ],
            )
            assert up.status_code == 201

            # 4. Trigger 8-stage pipeline & wait for completion
            proc = client.post(f"/api/meetings/{mid}/process", headers=headers)
            assert proc.status_code == 202

            final_status = None
            for _ in range(90):
                st = client.get(f"/api/meetings/{mid}/status", headers=headers).json()
                if st["status"] in {"completed", "failed"}:
                    final_status = st
                    break
                time.sleep(1.5)

            assert final_status is not None, "Pipeline timed out"
            assert final_status["status"] == "completed", f"Pipeline failed: {final_status.get('error_message')}"
            assert final_status["progress_percent"] == 100

            # 5. Reopen meeting and verify persisted multimodal + AI intelligence
            detail = client.get(f"/api/meetings/{mid}", headers=headers)
            assert detail.status_code == 200
            data = detail.json()
            assert data["summary"]
            assert len(data["decisions"]) >= 1
            assert len(data["action_items"]) >= 1
            assert "Priya" in data["normalized_transcript"] or "penetration" in data["normalized_transcript"].lower()
            assert "read replicas" in data["normalized_transcript"].lower()

            # 6. Ask RAG Assistant
            ask = client.post(
                "/api/assistant/ask",
                headers=headers,
                json={
                    "question": "Who is responsible for the deployment runbook and what was decided about read replicas?",
                    "meeting_id": mid,
                    "include_cross_meeting": False,
                },
            )
            assert ask.status_code == 200
            ans = ask.json()
            assert ans["grounded"] is True
            assert "Tom" in ans["answer"]
            assert len(ans["citations"]) >= 1
    finally:
        get_engine().dispose()
        if TEST_DB.exists():
            TEST_DB.unlink(missing_ok=True)
        if TEST_STORAGE.exists():
            shutil.rmtree(TEST_STORAGE, ignore_errors=True)
