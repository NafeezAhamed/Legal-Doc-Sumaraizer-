"""
Legal text processing pipeline (Gemini) – updated with multi-language & trust.
"""
import json
from . import gemini
from .trust import calculate_trust   # NEW

SUMMARY_MIN_WORDS = 40


class PipelineError(Exception):
    """Raised when the summarize/translate pipeline fails."""


def _gemini_process(
    text: str = "",
    file_bytes: bytes | None = None,
    mime_type: str | None = None,
    language: str = "Bengali",
) -> dict:
    is_file = file_bytes is not None

    properties = {
        "summary": {"type": "STRING"},
        "translation": {"type": "STRING"},
        "simplified": {"type": "STRING"},
    }
    required = ["translation", "simplified"]

    if is_file:
        properties = {"source_text": {"type": "STRING"}, **properties}
        required = ["source_text", *required]
        source_field = "- \"source_text\": the full text of the document, transcribed verbatim.\n"
        intro = "A legal document is attached. Read it, then"
        extra_parts = [gemini.media_part(file_bytes, mime_type or "application/pdf")]
        want_summary = True
    else:
        source_field = ""
        intro = "Read the English legal text below, then"
        extra_parts = []
        want_summary = len(text.split()) >= SUMMARY_MIN_WORDS

    summary_field = (
        "- \"summary\": a concise English summary (2–4 sentences). If too short, leave empty.\n"
        if want_summary
        else "- \"summary\": leave as an empty string — text too short.\n"
    )
    translation_field = f'- "translation": an accurate, fluent {language} translation of the summary (or full text if no summary).\n'
    simplified_field = f'- "simplified": a plain-language {language} version of that translation, easy for a non-lawyer.\n'

    prompt = (
        "You are a legal-document assistant for Bangladeshi legal texts. "
        f"{intro} return a JSON object with these fields:\n"
        + source_field
        + summary_field
        + translation_field
        + simplified_field
    )
    if not is_file:
        prompt += f"\nTEXT:\n{text}"

    schema = {"type": "OBJECT", "properties": properties, "required": required}

    try:
        raw = gemini.generate(
            [gemini.text_part(prompt), *extra_parts],
            response_schema=schema,
            temperature=0.2,
        )
    except gemini.GeminiError as exc:
        raise PipelineError(str(exc)) from exc

    try:
        data = json.loads(raw)
    except (ValueError, TypeError) as exc:
        raise PipelineError("The summarization service returned an unexpected response.") from exc

    summary = (data.get("summary") or "").strip()
    translation = (data.get("translation") or "").strip()
    simplified = (data.get("simplified") or "").strip()
    source_text = (data.get("source_text") or "").strip() if is_file else text

    if not translation:
        raise PipelineError("The summarization service returned no translation.")
    if is_file and not source_text:
        raise PipelineError("No readable text could be extracted from the file.")

    # Quality check (feature 2)
    flag, reason = _check_quality(translation, simplified)

    # NEW: Trust calculation
    trust_score, trust_label, _ = calculate_trust(
        original=source_text if is_file else text,
        summary=summary,
        translation=translation,
        simplified=simplified,
    )

    return {
        "source_text": source_text,
        "summary": summary if (want_summary and summary) else None,
        "translation": translation,
        "simplified": simplified or None,
        "quality_flag": flag,
        "flag_reason": reason,
        "trust_score": trust_score,
        "trust_label": trust_label,
    }


def _check_quality(translation: str, simplified: str) -> tuple[bool, str]:
    if not translation or not simplified:
        return False, ''
    trans_words = len(translation.split())
    simp_words = len(simplified.split())
    if trans_words == 0:
        return False, ''
    ratio = simp_words / trans_words
    if ratio > 0.85:
        return True, f'Simplified is {ratio:.0%} length of translation — may not be simpler'
    return False, ''


def summarize(
    text: str = "",
    *,
    file_bytes: bytes | None = None,
    mime_type: str | None = None,
    language: str = "Bengali",
) -> dict:
    if file_bytes is not None:
        if not file_bytes:
            raise PipelineError("The uploaded file is empty.")
        return _gemini_process(file_bytes=file_bytes, mime_type=mime_type, language=language)

    text = (text or "").strip()
    if not text:
        raise PipelineError("There is no text to summarize.")
    return _gemini_process(text=text, language=language)