from difflib import SequenceMatcher
import re
from typing import Iterable, Tuple
from app.schemas.meeting import VerificationMethod


def normalize_text(text: str) -> str:
    """Normalize smart quotes, dashes, and whitespace for resilient quote matching."""
    text = text.replace("\u2019", "'").replace("\u2018", "'")
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    text = text.replace("\u2013", "-").replace("\u2014", "-")
    return re.sub(r"\s+", " ", text).strip()


def find_snippet_span(snippet: str, transcript: str) -> Tuple[bool, VerificationMethod, int | None, int | None]:
    """Locate a snippet inside transcript using exact, normalized, or fuzzy matching."""
    clean_snippet = (snippet or "").strip()
    if not clean_snippet or not transcript:
        return False, "unverified", None, None

    # 1. Exact substring match
    idx = transcript.find(clean_snippet)
    if idx != -1:
        return True, "exact", idx, idx + len(clean_snippet)

    # 2. Case-insensitive / whitespace-normalized substring match
    norm_snippet = normalize_text(clean_snippet).lower()
    norm_transcript = normalize_text(transcript).lower()
    if norm_snippet and norm_snippet in norm_transcript:
        start_idx = norm_transcript.find(norm_snippet)
        return True, "exact", start_idx, start_idx + len(norm_snippet)

    # 3. Fuzzy window match for minor transcription punctuation differences
    words = norm_snippet.split()
    if len(words) >= 4:
        t_words = norm_transcript.split()
        win = len(words)
        best_ratio = 0.0
        for i in range(max(1, len(t_words) - win + 1)):
            candidate = " ".join(t_words[i : i + win])
            ratio = SequenceMatcher(None, norm_snippet, candidate).ratio()
            if ratio > best_ratio:
                best_ratio = ratio
                if best_ratio >= 0.88:
                    return True, "fuzzy", None, None
        if best_ratio >= 0.80:
            return True, "fuzzy", None, None

    return False, "unverified", None, None


def verify_items_against_text(items: Iterable[object], full_text: str) -> None:
    """Annotate extracted items with verification status, method, and spans."""
    for item in items:
        snippet = getattr(item, "source_snippet", "") or ""
        verified, method, start, end = find_snippet_span(snippet, full_text)
        setattr(item, "verified", verified)
        setattr(item, "verification_method", method)
        setattr(item, "match_start", start)
        setattr(item, "match_end", end)
        if not verified:
            conf = float(getattr(item, "confidence", 0.5))
            setattr(item, "confidence", min(conf, 0.55))
