# AUTO_MINUTES – Development Plan & Architecture Specification

## 1. Phase 1 Codebase Audit (Existing State)

### Existing Functionality & Files
- **Frontend (`frontend/`)**:
  - React `19.2.8` + Vite `8.3.0` + `lucide-react` + ESLint + Vitest (`@testing-library/react`, `jsdom`).
  - Single-page demo component in `frontend/src/App.jsx` that posts raw text to `POST http://127.0.0.1:8000/meetings/extract` and renders summary, participants, decisions, action items, open questions, and risks.
- **Backend (`backend/`)**:
  - Python `3.13.3` virtual environment (`backend/venv/`) with `fastapi==0.141.1`, `uvicorn==0.54.0`, `google-genai==2.25.0`, `SQLAlchemy==2.1.9`, `alembic==1.20.1`, `pydantic==2.13.5`, `pydantic-settings==2.16.3`, `python-multipart`, `cryptography`, `httpx`, `websockets`, `pytest`.
  - `.env` configured with `GEMINI_API_KEY`.
  - Partially upgraded modules:
    - `app/core/config.py`: `Settings` using `pydantic_settings`, SQLite default (`sqlite:///./autominutes.db`), CORS origins.
    - `app/core/logging.py`: structured stdout logger.
    - `app/db/base.py`, `app/db/session.py`: SQLAlchemy `Base`, engine factory with SQLite FK pragma, `init_db()`, `get_db()`.
    - `app/models/meeting.py`: ORM models for `Meeting`, `DecisionItem`, `ActionItemRecord`, `OpenQuestionItem`, `RiskItem`.
    - `app/schemas/meeting.py`: Pydantic v2 schemas for LLM extraction + verified API domain models.
    - `app/services/extraction.py`, `app/services/verification.py`, `app/routers/meetings.py`, `app/main.py`: earlier MVP extraction endpoint (`POST /meetings/extract`).

### Broken / Incomplete Parts Identified in Audit
1. `backend/app/services/extraction.py` imports `GEMINI_API_KEY` from `app.core.config`, which was replaced by `get_settings()`.
2. `backend/app/services/extraction.py` instantiates `MeetingRecord(**data)` directly against mismatched prompt JSON (`open_questions` as strings, missing `title`), while `ExtractedMeetingRecord` in `app/schemas/meeting.py` is unused.
3. `backend/app/db/session.py` (`init_db`, `get_db`) and `app/models/meeting.py` are not yet wired into `main.py` or `routers/meetings.py`.
4. `backend/requirements.txt` is missing `SQLAlchemy`, `alembic`, `pydantic-settings`, `python-multipart`, `pytest`, and multimodal/output libraries.
5. No authentication, workspaces, file uploads, multimodal extraction (audio/video/PDF/DOCX/PPTX/images), background processing jobs, RAG assistant, multi-format output generators, task management, analytics, or SaaS frontend UI exist yet.
6. Local environment check: Node.js `v22.19.0` and Python `3.13.3` are installed; MongoDB, Redis, system FFmpeg, and system Tesseract are not installed on the host.

---

## 2. Target Architecture

To preserve and build upon the existing FastAPI + SQLAlchemy + React + Gemini foundation while guaranteeing full local execution and testing without unconfigured external daemons:

- **Frontend (`frontend/`)**:
  - React 19 + Vite 8 + Tailwind CSS
  - React Router (`react-router-dom`) for all application pages & protected routes
  - Framer Motion for refined transitions and micro-interactions
  - Lucide React for iconography
  - Recharts for live database-driven analytics
  - Axios with JWT interceptor and centralized error handling
- **Backend & AI Platform (`backend/`)**:
  - **FastAPI** modular REST + SSE API (`/api/...`)
  - **SQLAlchemy** relational persistence (`sqlite:///./autominutes.db` default, PostgreSQL-compatible via `DATABASE_URL`) for:
    - `users`, `workspaces`, `workspace_members`, `meetings`, `meeting_files`, `content_segments`, `transcript_segments`, `meeting_results`, `decisions`, `action_items`, `open_questions`, `risks`, `processing_jobs`, `generated_outputs`, `vector_chunks`, `chat_messages`, `notifications`
  - **Authentication & Security**:
    - PBKDF2-HMAC-SHA256 password hashing (via stdlib `hashlib` + `hmac` / `cryptography`) + HS256 JWT tokens (`PyJWT`)
    - Protected endpoints, workspace ownership checks, private file storage (`backend/storage/`), file type/size validation, rate limiting middleware
  - **Background Job Engine**:
    - Persistent `ProcessingJob` records + async worker pool executing the 8 real pipeline stages, pushing live progress updates over Server-Sent Events (`/api/meetings/{id}/events`) and polling endpoints, with retry support
  - **Multimodal Extraction Engine**:
    - Audio (`MP3`, `WAV`, `M4A`, `OGG`, `WEBM`) & Video (`MP4`, `MOV`, `MKV`, `AVI`): `imageio-ffmpeg` (bundled static FFmpeg binary) for audio extraction, metadata & keyframe sampling + Gemini multimodal speech transcription with timestamps & speaker diarization + visual frame understanding
    - PDF (`PDF`): `pypdf` + `pdfplumber` text/table extraction with page numbers + scanned-page fallback to Gemini Vision OCR via `pypdfium2` page rendering
    - Word (`DOCX`): `python-docx` paragraphs, headings, tables
    - PowerPoint (`PPTX`): `python-pptx` slides, shapes, tables, speaker notes
    - Images (`JPG`, `JPEG`, `PNG`, `WEBP`): Pillow metadata + Gemini Vision OCR & whiteboard interpretation
    - Text (`TXT`, `MD`, `VTT`, `SRT`): direct transcript/notes parsing
    - Unified `ContentSegment` representation preserving source attribution, timestamps, page/slide numbers, and confidence
  - **AI Meeting Intelligence Engine**:
    - Structured extraction via `google-genai` (`gemini-4-hydrogen`, chunked + synthesis for long meetings)
    - Exact & fuzzy quote grounding verification (`services/verification.py`)
    - Zero-hallucination defaults (`unassigned` owner, `null` deadline when unspecified)
  - **RAG & Cross-Meeting Intelligence**:
    - Chunking + Gemini embeddings (`gemini-embedding-001`) stored in `vector_chunks` + NumPy cosine similarity retrieval (with optional FAISS acceleration)
    - Workspace-scoped current-meeting, historical-meeting, and cross-meeting comparison Q&A with evidence citations
  - **Output Generation Engine**:
    - PDF (`reportlab`), DOCX (`python-docx`), PPTX (`python-pptx`), TXT
    - Audio summary (`gemini-3.8-flash-tts` with offline `pyttsx3`/WAV fallback when unavailable)
    - Video recap (`Pillow` rendered 1280x720 slides + `imageio-ffmpeg` MP4 synthesis + audio track muxing)

---

## 3. Development Phases & Checklist

- [x] **Phase 1**: Inspect existing codebase, dependencies, environment, and `.env` configuration.
- [x] **Phase 2**: Create `DEVELOPMENT_PLAN.md` and finalize system architecture.
- [x] **Phase 3**: Install backend (`reportlab`, `python-docx`, `python-pptx`, `pypdf`, `pdfplumber`, `pypdfium2`, `pillow`, `imageio-ffmpeg`, `numpy`, `pyjwt`, `mutagen`) and frontend (`tailwindcss`, `@tailwindcss/vite`, `react-router-dom`, `framer-motion`, `recharts`, `axios`) dependencies.
- [x] **Phase 4**: Implement database models, JWT auth, workspaces, file upload validation, private storage, rate limiting, and core REST APIs.
- [x] **Phase 5**: Implement multimodal extraction pipeline (audio, video, PDF, DOCX, PPTX, images, text) and 8-stage persistent background job runner with SSE progress.
- [x] **Phase 6**: Implement AI Meeting Intelligence Engine (chunked summarization, topics, discussions, speaker summaries, decisions, action items, deadlines, unresolved issues, recommendations) and source verification.
- [x] **Phase 7**: Implement Multi-Format Output Generation Center (PDF, DOCX, PPTX, TXT, Audio, Video recap) with customization and preview.
- [x] **Phase 8**: Implement RAG vector indexing and AI Meeting Assistant (single-meeting + cross-meeting Q&A with citations).
- [x] **Phase 9**: Build the complete modern SaaS UI (Landing Page, Auth, Dashboard, Meeting Creation, Multimodal Upload Center, Processing Monitor, Meeting Workspace with 13 sections, AI Assistant, Output Center, Task Management with Kanban/List/Calendar, Meeting History, Analytics, Settings) with light/dark theme toggle.
- [x] **Phase 10**: Run comprehensive unit, API, AI, and end-to-end workflow tests; fix any issues; finalize `README.md` and deployment docs.
