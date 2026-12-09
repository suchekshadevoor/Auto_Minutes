import logging
import math
import re
from typing import Optional
import numpy as np
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.meeting import ChatMessage, ContentSegment, Meeting, VectorChunk
from app.schemas.assistant import AssistantAskResponse, ChatMessageOut, CitationOut
from app.services.gemini_client import embed_texts, generate_structured

logger = logging.getLogger(__name__)


class RAGAnswerLLM(BaseModel):
    grounded: bool = Field(description="True if answer is supported by meeting records, false if info is missing")
    answer: str = Field(description="Clear, factual answer grounded strictly in the provided context")


def _fallback_lexical_embedding(text: str, dims: int = 128) -> list[float]:
    """Deterministic normalized hash vector fallback if embedding API is temporarily unavailable."""
    vec = [0.0] * dims
    tokens = re.findall(r"[a-z0-9]{2,}", text.lower())
    for tok in tokens:
        idx = hash(tok) % dims
        vec[idx] += 1.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def _build_chunks_for_meeting(meeting: Meeting) -> list[dict]:
    chunks: list[dict] = []

    # 1. Structured intelligence chunks
    summary_parts = [f"Meeting Title: {meeting.title}"]
    if meeting.meeting_date:
        summary_parts.append(f"Date: {meeting.meeting_date}")
    if meeting.participants:
        summary_parts.append(f"Participants: {', '.join(meeting.participants)}")
    if meeting.summary:
        summary_parts.append(f"Summary: {meeting.summary}")
    if meeting.detailed_summary:
        summary_parts.append(f"Detailed Summary: {meeting.detailed_summary}")

    chunks.append(
        {
            "source_file_id": None,
            "chunk_text": "\n".join(summary_parts),
            "speaker": None,
            "timestamp": None,
            "page_or_slide_number": None,
            "source_location": "Meeting Overview & Summary",
        }
    )

    if meeting.decisions:
        dec_lines = [
            f"Decision: {d.text} (Owner: {d.owner}; Ref: {d.source_ref or 'N/A'}; Quote: \"{d.source_snippet}\")"
            for d in meeting.decisions
        ]
        chunks.append(
            {
                "source_file_id": None,
                "chunk_text": "\n".join(dec_lines),
                "speaker": None,
                "timestamp": None,
                "page_or_slide_number": None,
                "source_location": "Decisions Register",
            }
        )

    if meeting.action_items:
        act_lines = [
            f"Action Item: {a.task} | Owner: {a.owner} | Deadline: {a.deadline or 'unconfirmed'} | Priority: {a.priority} | Status: {a.status} | Quote: \"{a.source_snippet}\""
            for a in meeting.action_items
        ]
        chunks.append(
            {
                "source_file_id": None,
                "chunk_text": "\n".join(act_lines),
                "speaker": None,
                "timestamp": None,
                "page_or_slide_number": None,
                "source_location": "Action Items Register",
            }
        )

    if meeting.open_questions or meeting.risks:
        issue_lines = [f"Unresolved Question: {q.text} (Resolved: {q.resolved})" for q in meeting.open_questions]
        issue_lines.extend(f"Risk/Blocker: {r.text} (Severity: {r.severity}, Mitigated: {r.mitigated})" for r in meeting.risks)
        chunks.append(
            {
                "source_file_id": None,
                "chunk_text": "\n".join(issue_lines),
                "speaker": None,
                "timestamp": None,
                "page_or_slide_number": None,
                "source_location": "Unresolved Issues & Risks",
            }
        )

    # 2. Content segments grouped into ~900-char semantic windows
    segments = list(meeting.segments)
    if segments:
        buf: list[str] = []
        buf_len = 0
        first_seg: ContentSegment = segments[0]
        for seg in segments:
            line = f"[{seg.timestamp or seg.source_location}] {f'{seg.speaker}: ' if seg.speaker else ''}{seg.extracted_text}".strip()
            if buf_len + len(line) > 900 and buf:
                chunks.append(
                    {
                        "source_file_id": first_seg.source_file_id,
                        "chunk_text": "\n".join(buf),
                        "speaker": first_seg.speaker,
                        "timestamp": first_seg.timestamp,
                        "page_or_slide_number": first_seg.page_or_slide_number,
                        "source_location": first_seg.source_location or "Transcript",
                    }
                )
                buf = []
                buf_len = 0
                first_seg = seg
            buf.append(line)
            buf_len += len(line)
        if buf:
            chunks.append(
                {
                    "source_file_id": first_seg.source_file_id,
                    "chunk_text": "\n".join(buf),
                    "speaker": first_seg.speaker,
                    "timestamp": first_seg.timestamp,
                    "page_or_slide_number": first_seg.page_or_slide_number,
                    "source_location": first_seg.source_location or "Transcript",
                }
            )
    elif meeting.normalized_transcript:
        raw = meeting.normalized_transcript
        for i in range(0, len(raw), 900):
            slice_txt = raw[i : i + 900].strip()
            if slice_txt:
                chunks.append(
                    {
                        "source_file_id": None,
                        "chunk_text": slice_txt,
                        "speaker": None,
                        "timestamp": None,
                        "page_or_slide_number": None,
                        "source_location": "Transcript",
                    }
                )

    return [c for c in chunks if c["chunk_text"].strip()]


def index_meeting_vectors(db: Session, meeting: Meeting) -> int:
    """Chunk meeting records, embed via Gemini, and persist VectorChunk rows."""
    db.execute(delete(VectorChunk).where(VectorChunk.meeting_id == meeting.id))
    raw_chunks = _build_chunks_for_meeting(meeting)
    if not raw_chunks:
        db.commit()
        return 0

    texts = [c["chunk_text"] for c in raw_chunks]
    model_used = "lexical-fallback"
    try:
        vectors, model_used = embed_texts(texts)
        if len(vectors) != len(texts):
            raise ValueError("Embedding count mismatch")
    except Exception as exc:
        logger.warning("Embedding API failed (%s); using lexical fallback vectors", exc)
        vectors = [_fallback_lexical_embedding(t) for t in texts]

    for chunk, vec in zip(raw_chunks, vectors):
        db.add(
            VectorChunk(
                workspace_id=meeting.workspace_id,
                meeting_id=meeting.id,
                source_file_id=chunk["source_file_id"],
                chunk_text=chunk["chunk_text"],
                speaker=chunk["speaker"],
                timestamp=chunk["timestamp"],
                page_or_slide_number=chunk["page_or_slide_number"],
                source_location=chunk["source_location"],
                embedding_json=vec,
                embedding_model=model_used,
            )
        )
    db.commit()
    return len(raw_chunks)


def _cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0.0:
        return 0.0
    return float(np.dot(a, b) / denom)


def _keyword_overlap_score(query: str, text: str) -> float:
    q_tokens = set(re.findall(r"[a-z0-9]{3,}", query.lower()))
    if not q_tokens:
        return 0.0
    t_lower = text.lower()
    hits = sum(1 for tok in q_tokens if tok in t_lower)
    return hits / len(q_tokens)


def ask_assistant(
    db: Session,
    *,
    user_id: str,
    workspace_ids: list[str],
    question: str,
    meeting_id: Optional[str] = None,
    workspace_id: Optional[str] = None,
    include_cross_meeting: bool = True,
) -> AssistantAskResponse:
    """Retrieve workspace-scoped meeting chunks, generate grounded RAG answer, and persist history."""
    target_workspaces = [workspace_id] if workspace_id and workspace_id in workspace_ids else workspace_ids

    # Persist user message
    user_msg = ChatMessage(
        workspace_id=workspace_id or (target_workspaces[0] if target_workspaces else None),
        meeting_id=meeting_id,
        user_id=user_id,
        role="user",
        content=question.strip(),
        citations_json=[],
    )
    db.add(user_msg)
    db.flush()

    # Load accessible meetings in scope
    stmt = select(Meeting).where(Meeting.archived == False)  # noqa: E712
    if target_workspaces:
        stmt = stmt.where((Meeting.workspace_id.in_(target_workspaces)) | (Meeting.user_id == user_id))
    else:
        stmt = stmt.where(Meeting.user_id == user_id)

    if meeting_id and not include_cross_meeting:
        stmt = stmt.where(Meeting.id == meeting_id)

    meetings = list(db.scalars(stmt.order_by(Meeting.created_at.desc())).all())
    meeting_map = {m.id: m for m in meetings}

    if not meetings:
        answer_text = "There are no meetings in your workspace yet. Create a meeting and upload files or transcripts so I can answer questions grounded in your records."
        assistant_msg = ChatMessage(
            workspace_id=user_msg.workspace_id,
            meeting_id=meeting_id,
            user_id=user_id,
            role="assistant",
            content=answer_text,
            citations_json=[],
        )
        db.add(assistant_msg)
        db.commit()
        db.refresh(user_msg)
        db.refresh(assistant_msg)
        return AssistantAskResponse(
            answer=answer_text,
            grounded=False,
            citations=[],
            user_message=ChatMessageOut(
                id=user_msg.id,
                meeting_id=user_msg.meeting_id,
                role=user_msg.role,
                content=user_msg.content,
                citations=[],
                created_at=user_msg.created_at,
            ),
            assistant_message=ChatMessageOut(
                id=assistant_msg.id,
                meeting_id=assistant_msg.meeting_id,
                role=assistant_msg.role,
                content=assistant_msg.content,
                citations=[],
                created_at=assistant_msg.created_at,
            ),
        )

    # Load VectorChunks for accessible meetings
    scoped_ids = [meeting_id] if (meeting_id and not include_cross_meeting) else list(meeting_map.keys())
    chunks = list(db.scalars(select(VectorChunk).where(VectorChunk.meeting_id.in_(scoped_ids))).all())

    # Embed query if dense chunks exist
    q_vec = None
    has_dense = any(c.embedding_model != "lexical-fallback" and len(c.embedding_json) > 128 for c in chunks)
    if has_dense:
        try:
            vecs, _ = embed_texts([question])
            if vecs:
                q_vec = np.array(vecs[0], dtype=np.float32)
        except Exception:
            q_vec = None

    q_lex = np.array(_fallback_lexical_embedding(question), dtype=np.float32)

    scored: list[tuple[float, VectorChunk]] = []
    for ch in chunks:
        kw_score = _keyword_overlap_score(question, ch.chunk_text)
        sim_score = 0.0
        if q_vec is not None and ch.embedding_json and len(ch.embedding_json) == len(q_vec):
            sim_score = _cosine_similarity(q_vec, np.array(ch.embedding_json, dtype=np.float32))
        elif ch.embedding_json and len(ch.embedding_json) == len(q_lex):
            sim_score = _cosine_similarity(q_lex, np.array(ch.embedding_json, dtype=np.float32))

        # Slight boost for focused current meeting when both current & cross-meeting are enabled
        meeting_boost = 0.12 if (meeting_id and ch.meeting_id == meeting_id) else 0.0
        total_score = (0.65 * max(0.0, sim_score)) + (0.35 * kw_score) + meeting_boost
        scored.append((total_score, ch))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    top_hits = scored[:8]

    # Add chronological meeting catalog so cross-meeting & "previous meeting" queries work cleanly
    catalog_lines = [
        f"- {m.title} (ID: {m.id}, Date: {m.meeting_date or m.created_at.strftime('%Y-%m-%d')}, Status: {m.status}, Participants: {', '.join(m.participants) or 'N/A'})"
        for m in meetings[:12]
    ]

    context_blocks: list[str] = []
    citations: list[CitationOut] = []
    for score, ch in top_hits:
        m = meeting_map.get(ch.meeting_id)
        m_title = m.title if m else "Meeting"
        ref_parts = [m_title]
        if ch.timestamp:
            ref_parts.append(ch.timestamp)
        if ch.page_or_slide_number:
            ref_parts.append(f"Page/Slide {ch.page_or_slide_number}")
        if ch.source_location:
            ref_parts.append(ch.source_location)
        header = " | ".join(ref_parts)
        context_blocks.append(f"[SOURCE: {header}]\n{ch.chunk_text}")
        citations.append(
            CitationOut(
                meeting_id=ch.meeting_id,
                meeting_title=m_title,
                speaker=ch.speaker,
                timestamp=ch.timestamp,
                page_or_slide_number=ch.page_or_slide_number,
                source_location=ch.source_location,
                excerpt=ch.chunk_text[:280] + ("..." if len(ch.chunk_text) > 280 else ""),
                score=round(float(score), 3),
            )
        )

    prompt = (
        "You are the AUTO_MINUTES AI Meeting Assistant.\n"
        "Answer the user's question STRICTLY using ONLY the retrieved meeting records below.\n"
        "Rules:\n"
        "- Cite specific meeting titles, speakers, timestamps, or page/slide numbers when stating facts.\n"
        "- If the user asks about a comparison or previous meeting, compare the relevant meetings in chronological order.\n"
        "- If the answer is NOT present in the retrieved records, set `grounded` to false and state clearly that the information is unavailable in the meeting records. NEVER fabricate facts.\n\n"
        f"Available Meetings (Newest first):\n{chr(10).join(catalog_lines)}\n\n"
        f"Focused Meeting ID: {meeting_id or 'All workspace meetings'}\n\n"
        f"Retrieved Excerpts:\n{chr(10).join(context_blocks) if context_blocks else 'No indexed excerpts available yet.'}\n\n"
        f"User Question: {question}"
    )

    try:
        llm_resp = generate_structured(contents=prompt, schema_cls=RAGAnswerLLM, temperature=0.1)
        answer_text = llm_resp.answer.strip()
        grounded = llm_resp.grounded
    except Exception as exc:
        logger.error("RAG answer generation failed: %s", exc)
        answer_text = f"Unable to generate AI answer right now ({exc})."
        grounded = False

    citations_dicts = [c.model_dump() for c in citations] if grounded else []
    assistant_msg = ChatMessage(
        workspace_id=user_msg.workspace_id,
        meeting_id=meeting_id,
        user_id=user_id,
        role="assistant",
        content=answer_text,
        citations_json=citations_dicts,
    )
    db.add(assistant_msg)
    db.commit()
    db.refresh(user_msg)
    db.refresh(assistant_msg)

    return AssistantAskResponse(
        answer=answer_text,
        grounded=grounded,
        citations=citations if grounded else [],
        user_message=ChatMessageOut(
            id=user_msg.id,
            meeting_id=user_msg.meeting_id,
            role=user_msg.role,
            content=user_msg.content,
            citations=[],
            created_at=user_msg.created_at,
        ),
        assistant_message=ChatMessageOut(
            id=assistant_msg.id,
            meeting_id=assistant_msg.meeting_id,
            role=assistant_msg.role,
            content=assistant_msg.content,
            citations=citations if grounded else [],
            created_at=assistant_msg.created_at,
        ),
    )
