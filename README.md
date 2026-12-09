# AUTO_MINUTES — AI-Powered Multimodal Meeting Intelligence & Productivity Platform

**Tagline:** *Your Meetings. Intelligently Organized.*

**Core Workflow:** `UPLOAD ONCE → UNDERSTAND EVERYTHING → GENERATE ANYTHING → KNOW WHAT TO DO NEXT`

AUTO_MINUTES is a full-stack multimodal meeting intelligence platform that ingests audio recordings, video recordings, PDFs, Word documents, PowerPoint presentations, whiteboard/document images, and raw transcripts together into one unified meeting workspace—extracting verified decisions, accountable action items, speaker summaries, cross-meeting RAG Q&A, and multi-format deliverables.

---

## Key Features

- **Multimodal Ingestion & Processing Engine (8-Stage Pipeline with SSE Progress)**:
  - **Audio** (`.mp3`, `.wav`, `.m4a`, `.ogg`, `.flac`, `.aac`): metadata inspection + Gemini speaker-diarized timestamped transcription.
  - **Video** (`.mp4`, `.mov`, `.mkv`, `.avi`, `.webm`): FFmpeg audio extraction + transcription + FFmpeg keyframe sampling + Gemini Vision OCR/screen understanding.
  - **PDF** (`.pdf`): `pypdf` + `pdfplumber` text & table extraction with page citations, plus automatic `pypdfium2` + Gemini Vision OCR fallback for scanned pages.
  - **Word** (`.docx`) & **PowerPoint** (`.pptx`): paragraphs, headings, tables, slide text, and speaker notes with slide numbers.
  - **Images** (`.jpg`, `.jpeg`, `.png`, `.webp`): Vision OCR for whiteboards, handwritten notes, and diagrams.
  - **Transcripts** (`.txt`, `.md`, `.srt`, `.vtt`): speaker & timestamp parsing.
- **Grounded AI Meeting Intelligence**:
  - Summary, Executive Briefing, Detailed Narrative, Key Topics, Important Discussions, Speaker Summaries, Decisions, Action Items, Deadlines, Unresolved Issues & Risks, and Follow-Up Recommendations.
  - Server-side exact/fuzzy quote grounding (`verification.py`) and strict anti-hallucination defaults (`unassigned` owner, `null` deadline when omitted).
- **RAG & Cross-Meeting AI Assistant**:
  - Workspace-scoped vector indexing (`gemini-embedding-001`) + cosine/keyword retrieval over `vector_chunks`.
  - Supports single-meeting Q&A, historical queries, and cross-meeting comparisons with clickable evidence citations.
- **Multi-Format Output Generation Center**:
  - **PDF** (`reportlab`), **DOCX** (`python-docx`), **PPTX** (`python-pptx` with customizable themes), **TXT**, **Audio Summary** (`gemini-3.8-flash-tts`), and **Video Recap MP4** (`Pillow` + `imageio-ffmpeg` FFmpeg encoder), all driven by a single canonical report model.
- **Task Management, Analytics & SaaS Workspace**:
  - Kanban, List, and Calendar task views with overdue detection and confirmation toggles.
  - Live Recharts analytics computed from persisted database records.
  - JWT authentication, PBKDF2-HMAC-SHA256 password hashing, workspace-level isolation, rate limiting, and dark/light theme support.

---

## Technology Stack

- **Frontend**: React 19, Vite 8, Tailwind CSS v4, React Router v7, Framer Motion, Recharts, Lucide React, Axios
- **Backend & AI Service**: Python 3.13, FastAPI, Uvicorn, SQLAlchemy 2, SQLite (default) / PostgreSQL-ready, PyJWT, `google-genai` (`gemini-4-hydrogen`, `gemini-embedding-001`, `gemini-3.8-flash-tts`), `imageio-ffmpeg`, `pypdf`, `pdfplumber`, `pypdfium2`, `python-docx`, `python-pptx`, `reportlab`, `Pillow`, `mutagen`, `numpy`

---

## Project Structure

```text
Auto_Minutes/
├── backend/
│   ├── app/
│   │   ├── core/          # Settings, PBKDF2+JWT security, logging, rate limiting
│   │   ├── db/            # SQLAlchemy engine, session factory, init_db
│   │   ├── models/        # Users, Workspaces, Meetings, Files, Segments, Jobs, Outputs, Vectors
│   │   ├── routers/       # REST + SSE endpoints (auth, workspaces, meetings, tasks, outputs, assistant, analytics, notifications, settings)
│   │   ├── schemas/       # Pydantic v2 domain & LLM extraction schemas
│   │   └── services/      # Multimodal extractors, Gemini client, verification, intelligence, RAG, outputs, job runner
│   ├── tests/             # Unit, API, and live multimodal E2E tests
│   ├── .env.example
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/           # Axios client & API helpers
│   │   ├── components/    # AppShell, UI primitives, ProcessingMonitor, AssistantPanel, OutputGeneratorPanel
│   │   ├── context/       # AuthContext, ThemeContext, ToastContext
│   │   └── pages/         # Landing, Auth, Dashboard, NewMeeting, MeetingWorkspace, History, Tasks, Assistant, Outputs, Analytics, Settings
│   └── package.json
├── DEVELOPMENT_PLAN.md
└── README.md
```

---

## Setup & Installation

### 1. Backend Setup

```bash
cd backend
python -m venv venv
# Windows PowerShell:
.\venv\Scripts\Activate.ps1
# macOS/Linux:
# source venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
```

Edit `backend/.env` and configure:
- `GEMINI_API_KEY`: Your Google Gemini API key (required for AI transcription, Vision OCR, summarization, embeddings, TTS, and RAG Q&A).
- `JWT_SECRET_KEY`: A strong random secret key for JWT signing.
- `DATABASE_URL`: Defaults to `sqlite:///./autominutes.db` (can be pointed to PostgreSQL).

Start the backend server:
```bash
uvicorn app.main:app --reload --port 8000
```
API docs are available automatically at `http://127.0.0.1:8000/docs`.

### 2. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.

---

## API Endpoints Overview

- `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`, `POST /api/auth/logout`
- `GET/POST /api/workspaces`
- `GET/POST /api/meetings`, `GET/PATCH/DELETE /api/meetings/{id}`
- `POST/DELETE /api/meetings/{id}/files`, `POST /api/meetings/{id}/process`, `GET /api/meetings/{id}/status`, `GET /api/meetings/{id}/events` (SSE), `POST /api/meetings/{id}/regenerate`
- `GET /api/tasks`, `GET /api/tasks/stats`, `PATCH/DELETE /api/tasks/{id}`
- `GET /api/outputs/meetings/{id}`, `POST /api/outputs/meetings/{id}/preview`, `POST /api/outputs/meetings/{id}/generate`, `GET /api/outputs/{output_id}/download`
- `POST /api/assistant/ask`, `GET/DELETE /api/assistant/history`
- `GET /api/analytics/overview`
- `GET /api/notifications`, `PATCH /api/notifications/{id}/read`, `POST /api/notifications/read-all`
- `GET/PATCH /api/settings`, `GET /api/settings/storage`, `DELETE /api/settings/account`

---

## Testing

### Backend Unit, API & Output Generation Tests
```bash
backend\venv\Scripts\pytest.exe backend/tests/test_autominutes.py -v
```

### Live End-to-End AI & Multimodal Workflow Test (Requires `GEMINI_API_KEY` + network)
```bash
backend\venv\Scripts\pytest.exe backend/tests/test_live_ai_e2e.py -v
```

### Frontend Lint, Unit Tests & Production Build
```bash
cd frontend
npm run lint
npx vitest run
npm run build
```

---

## Deployment Notes

1. Set a production `JWT_SECRET_KEY`, `GEMINI_API_KEY`, `ALLOWED_ORIGINS` (your frontend origin), and `DATABASE_URL` (PostgreSQL recommended for multi-worker deployments).
2. Build the frontend (`cd frontend && npm run build`) and serve `frontend/dist/` via Nginx, Caddy, or a CDN, proxying `/api` to Uvicorn/Gunicorn (`uvicorn app.main:app --host 0.0.0.0 --port 8000`).
3. Ensure `backend/storage/` is mounted on persistent private disk storage (never exposed as public static files).
