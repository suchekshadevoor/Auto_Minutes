import io
import os
from pathlib import Path
import sys
import time
import wave

import pytest
from docx import Document as DocxDocument
from fastapi.testclient import TestClient
from PIL import Image
from pptx import Presentation
from reportlab.pdfgen import canvas

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Use isolated test database & storage before importing app
TEST_DB = BACKEND_DIR / "test_autominutes.db"
TEST_STORAGE = BACKEND_DIR / "test_storage"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["STORAGE_DIR"] = str(TEST_STORAGE)

from app.core.config import get_settings  # noqa: E402
get_settings.cache_clear()

from app.db.session import get_engine, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services.multimodal import extract_docx, extract_pdf, extract_pptx  # noqa: E402
from app.services.verification import find_snippet_span  # noqa: E402


@pytest.fixture(scope="module")
def client():
    if TEST_DB.exists():
        TEST_DB.unlink()
    init_db()
    with TestClient(app) as c:
        yield c
    get_engine().dispose()
    if TEST_DB.exists():
        TEST_DB.unlink(missing_ok=True)
    if TEST_STORAGE.exists():
        import shutil
        shutil.rmtree(TEST_STORAGE, ignore_errors=True)


def _create_sample_docx(path: Path) -> None:
    doc = DocxDocument()
    doc.add_heading("Sprint Kickoff Notes", level=1)
    doc.add_paragraph("Sarah confirmed the release date is April 10th.")
    tbl = doc.add_table(rows=2, cols=2)
    tbl.rows[0].cells[0].text = "Owner"
    tbl.rows[0].cells[1].text = "Task"
    tbl.rows[1].cells[0].text = "Tom"
    tbl.rows[1].cells[1].text = "Finalize API documentation"
    doc.save(str(path))


def _create_sample_pptx(path: Path) -> None:
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "Q2 Architecture Goals"
    slide.placeholders[1].text = "Migrate storage to encrypted private buckets."
    slide.notes_slide.notes_text_frame.text = "Speaker Note: Check retention policy with security."
    prs.save(str(path))


def _create_sample_pdf(path: Path) -> None:
    c = canvas.Canvas(str(path))
    c.drawString(72, 720, "AUTO_MINUTES Sample Budget Review")
    c.drawString(72, 700, "Decision: Approved $12,000 cloud budget for Q2.")
    c.save()


def test_health_endpoint(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_verification_matching():
    transcript = "Sarah: We agreed to launch on March 15th.\nTom: I’ll prepare the release checklist."
    ok, method, start, _ = find_snippet_span("We agreed to launch on March 15th.", transcript)
    assert ok and method == "exact" and start is not None

    ok2, method2, _, _ = find_snippet_span("I'll prepare the release checklist.", transcript)
    assert ok2 and method2 == "exact"

    ok3, method3, _, _ = find_snippet_span("This sentence was never spoken", transcript)
    assert not ok3 and method3 == "unverified"


def test_document_extractors(tmp_path: Path):
    docx_path = tmp_path / "notes.docx"
    _create_sample_docx(docx_path)
    docx_res = extract_docx(docx_path, "f1", "notes.docx")
    assert len(docx_res.segments) == 1
    assert "April 10th" in docx_res.segments[0].extracted_text
    assert "Finalize API documentation" in docx_res.segments[0].extracted_text

    pptx_path = tmp_path / "deck.pptx"
    _create_sample_pptx(pptx_path)
    pptx_res = extract_pptx(pptx_path, "f2", "deck.pptx")
    assert any("Q2 Architecture Goals" in s.extracted_text for s in pptx_res.segments)
    assert any("retention policy" in s.extracted_text for s in pptx_res.segments)

    pdf_path = tmp_path / "budget.pdf"
    _create_sample_pdf(pdf_path)
    pdf_res = extract_pdf(pdf_path, "f3", "budget.pdf")
    assert len(pdf_res.segments) == 1
    assert "Approved $12,000" in pdf_res.segments[0].extracted_text


def test_auth_and_workspace_isolation(client: TestClient):
    # Protected endpoint requires auth
    assert client.get("/api/meetings").status_code == 401

    # Register User A
    r1 = client.post(
        "/api/auth/register",
        json={
            "full_name": "Alice Tester",
            "email": "alice@example.com",
            "password": "Password123!",
            "organization": "Alpha Lab",
        },
    )
    assert r1.status_code == 201
    token_a = r1.json()["access_token"]
    ws_a = r1.json()["workspaces"][0]["id"]

    # Duplicate register fails
    dup = client.post(
        "/api/auth/register",
        json={"full_name": "Alice", "email": "alice@example.com", "password": "Password123!"},
    )
    assert dup.status_code == 409

    # Wrong password fails
    bad_login = client.post("/api/auth/login", json={"email": "alice@example.com", "password": "wrong"})
    assert bad_login.status_code == 401

    # Create meeting for User A
    m_res = client.post(
        "/api/meetings",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "workspace_id": ws_a,
            "title": "Confidential Roadmap",
            "transcript_text": "Alice: Let's ship v2 next Tuesday.",
        },
    )
    assert m_res.status_code == 201
    meeting_id = m_res.json()["id"]

    # Register User B and verify access isolation
    r2 = client.post(
        "/api/auth/register",
        json={"full_name": "Bob Intruder", "email": "bob@example.com", "password": "Password123!"},
    )
    token_b = r2.json()["access_token"]
    forbidden = client.get(f"/api/meetings/{meeting_id}", headers={"Authorization": f"Bearer {token_b}"})
    assert forbidden.status_code == 403


def test_upload_validation_and_outputs_and_tasks(client: TestClient, tmp_path: Path):
    login = client.post("/api/auth/login", json={"email": "alice@example.com", "password": "Password123!"})
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Create meeting with multimodal files
    m_res = client.post(
        "/api/meetings",
        headers=headers,
        json={
            "title": "Q3 Launch Readiness",
            "meeting_type": "Sprint Planning",
            "organization": "Alpha Lab",
            "transcript_text": "Alice: We decided to launch on May 1st.\nBob: I will finish QA testing by April 25th.",
        },
    )
    assert m_res.status_code == 201
    mid = m_res.json()["id"]

    # Reject unsupported extension
    bad_up = client.post(
        f"/api/meetings/{mid}/files",
        headers=headers,
        files={"files": ("malware.exe", b"MZ...", "application/octet-stream")},
    )
    assert bad_up.status_code == 400

    # Accept valid DOCX & TXT uploads
    docx_path = tmp_path / "agenda.docx"
    _create_sample_docx(docx_path)
    up = client.post(
        f"/api/meetings/{mid}/files",
        headers=headers,
        files=[
            ("files", ("agenda.docx", docx_path.read_bytes(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")),
            ("files", ("notes.txt", b"Alice: Confirm security audit before launch.", "text/plain")),
        ],
    )
    assert up.status_code == 201
    assert len(up.json()) == 2

    # Manually populate summary + decision + action item to test outputs, tasks, analytics deterministically
    client.patch(
        f"/api/meetings/{mid}",
        headers=headers,
        json={"summary": "Team agreed to launch Q3 release on May 1st following QA completion on April 25th."},
    )
    dec = client.post(
        f"/api/meetings/{mid}/decisions",
        headers=headers,
        json={"text": "Launch Q3 release on May 1st", "owner": "Alice"},
    )
    assert dec.status_code == 201

    task = client.post(
        f"/api/meetings/{mid}/action-items",
        headers=headers,
        json={"task": "Finish QA testing", "owner": "Bob", "deadline": "April 25th", "due_date": "2026-04-25", "priority": "high"},
    )
    assert task.status_code == 201
    tid = task.json()["id"]

    # Test Task list, update, stats
    t_list = client.get("/api/tasks", headers=headers)
    assert t_list.status_code == 200
    assert any(t["id"] == tid for t in t_list.json())

    t_upd = client.patch(f"/api/tasks/{tid}", headers=headers, json={"status": "done"})
    assert t_upd.status_code == 200
    assert t_upd.json()["status"] == "done"

    stats = client.get("/api/tasks/stats", headers=headers)
    assert stats.status_code == 200
    assert stats.json()["done_count"] >= 1

    # Test real PDF, DOCX, PPTX, TXT, MP4 output generation & download
    for fmt, rtype in [("pdf", "formal_mom"), ("docx", "detailed_summary"), ("pptx", "presentation"), ("txt", "quick_summary"), ("mp4", "video_recap")]:
        gen = client.post(
            f"/api/outputs/meetings/{mid}/generate",
            headers=headers,
            json={"report_type": rtype, "output_format": fmt, "organization_name": "Alpha Lab"},
        )
        assert gen.status_code == 201, f"Failed generating {fmt}: {gen.text}"
        out_id = gen.json()["id"]
        assert gen.json()["size_bytes"] > 0

        dl = client.get(f"/api/outputs/{out_id}/download", headers=headers)
        assert dl.status_code == 200
        assert len(dl.content) > 0

    # Test Analytics endpoint reflects real DB records
    ana = client.get("/api/analytics/overview", headers=headers)
    assert ana.status_code == 200
    assert ana.json()["total_meetings"] >= 2
    assert ana.json()["completed_tasks"] >= 1
