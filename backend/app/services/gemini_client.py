import base64
import json
import logging
import time
from typing import Any, Optional, Type, TypeVar
from google import genai
from google.genai import errors, types
from pydantic import BaseModel
from app.core.config import get_settings

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)

RETRYABLE_CODES = {429, 500, 503, 504}
FALLBACK_MODELS = ["gemini-4-argon", "gemini-3.5-flash-lite", "gemini-4-neon"]


def get_genai_client() -> genai.Client:
    """Return configured google-genai Client or raise a clear configuration error."""
    settings = get_settings()
    api_key = (settings.gemini_api_key or "").strip()
    if not api_key or api_key == "your_key_here":
        raise RuntimeError(
            "GEMINI_API_KEY is not configured. Set GEMINI_API_KEY in backend/.env to enable AI processing."
        )
    return genai.Client(api_key=api_key)


def _strip_json_fences(raw_text: str) -> str:
    text = (raw_text or "").strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


def _call_with_retry(fn, max_attempts: int = 3):
    delay = 2.0
    for attempt in range(1, max_attempts + 1):
        try:
            return fn()
        except errors.APIError as exc:
            if exc.code not in RETRYABLE_CODES or attempt == max_attempts:
                raise
            logger.warning("Gemini API transient error (%s), retrying in %.1fs", exc.code, delay)
            time.sleep(delay)
            delay *= 2


def _generate_with_fallback(primary_model: str, contents: Any, config: types.GenerateContentConfig):
    """Call Gemini on primary model with retry, falling back across configured models on 429/503."""
    client = get_genai_client()
    candidates = [primary_model, *[m for m in FALLBACK_MODELS if m != primary_model]]
    last_err: Optional[Exception] = None
    for idx, model_name in enumerate(candidates):
        try:
            attempts = 3 if idx == 0 else 2
            return _call_with_retry(
                lambda m=model_name: client.models.generate_content(
                    model=m,
                    contents=contents,
                    config=config,
                ),
                max_attempts=attempts,
            )
        except errors.APIError as exc:
            last_err = exc
            if exc.code not in RETRYABLE_CODES:
                raise
            logger.warning("Model %s unavailable (%s); trying next fallback model", model_name, exc.code)
    if last_err:
        raise last_err
    raise RuntimeError("No Gemini model candidates succeeded")


def generate_structured(
    contents: Any,
    schema_cls: Type[T],
    *,
    model: Optional[str] = None,
    system_instruction: Optional[str] = None,
    temperature: float = 0.2,
) -> T:
    """Call Gemini with JSON schema enforcement and validate into a Pydantic model."""
    settings = get_settings()
    target_model = model or settings.gemini_model
    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        temperature=temperature,
        response_mime_type="application/json",
        response_json_schema=schema_cls.model_json_schema(),
    )
    response = _generate_with_fallback(target_model, contents, config)
    cleaned = _strip_json_fences(response.text or "")
    if not cleaned:
        raise ValueError("Gemini returned an empty response for structured extraction")
    return schema_cls.model_validate(json.loads(cleaned))


def generate_text(
    contents: Any,
    *,
    model: Optional[str] = None,
    system_instruction: Optional[str] = None,
    temperature: float = 0.3,
) -> str:
    """Call Gemini for plain text / markdown output."""
    settings = get_settings()
    target_model = model or settings.gemini_model
    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        temperature=temperature,
    )
    response = _generate_with_fallback(target_model, contents, config)
    return (response.text or "").strip()


def embed_texts(texts: list[str]) -> tuple[list[list[float]], str]:
    """Generate dense embeddings for a list of strings using Gemini embedding model."""
    if not texts:
        return [], ""

    settings = get_settings()
    client = get_genai_client()
    model_name = settings.gemini_embedding_model

    vectors: list[list[float]] = []
    batch_size = 32
    for start in range(0, len(texts), batch_size):
        batch = texts[start : start + batch_size]
        resp = _call_with_retry(
            lambda b=batch: client.models.embed_content(
                model=model_name,
                contents=b,
            )
        )
        for emb in resp.embeddings or []:
            vectors.append(list(emb.values))
    return vectors, model_name


def upload_and_wait_file(file_path: str, mime_type: str):
    """Upload a larger media file via Gemini Files API and wait until active."""
    client = get_genai_client()
    uploaded = client.files.upload(file=file_path, config={"mime_type": mime_type})
    deadline = time.time() + 180
    while getattr(uploaded, "state", None) and getattr(uploaded.state, "name", "") == "PROCESSING":
        if time.time() > deadline:
            raise TimeoutError(f"Timed out waiting for Gemini file processing: {file_path}")
        time.sleep(2)
        uploaded = client.files.get(name=uploaded.name)
    if getattr(uploaded, "state", None) and getattr(uploaded.state, "name", "") == "FAILED":
        raise RuntimeError(f"Gemini file processing failed for {file_path}")
    return uploaded


def generate_speech_wav_bytes(text: str) -> tuple[bytes, str]:
    """Generate speech audio bytes using Gemini TTS (returns (bytes, mime_type))."""
    settings = get_settings()
    client = get_genai_client()
    interaction = _call_with_retry(
        lambda: client.interactions.create(
            model=settings.gemini_tts_model,
            input=text[:4500],
            response_modalities=["audio"],
        )
    )
    audio_obj = getattr(interaction, "output_audio", None)
    if not audio_obj or not getattr(audio_obj, "data", None):
        raise RuntimeError("TTS model did not return audio data")

    raw = audio_obj.data
    audio_bytes = base64.b64decode(raw) if isinstance(raw, str) else bytes(raw)
    mime_type = getattr(audio_obj, "mime_type", None) or "audio/wav"
    return audio_bytes, mime_type
