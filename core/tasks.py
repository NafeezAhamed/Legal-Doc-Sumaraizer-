from celery import shared_task
from .summarizer import summarize
from .models import TextEntry
import io

@shared_task
def process_entry(entry_id, pdf_bytes, filename):
    # Extract text from PDF bytes using your existing OCR/extraction function
    # For demonstration, we assume you have a function extract_text_from_pdf_bytes
    # that returns the plain text.
    # If not, you can pass the bytes directly to summarize(file_bytes=...)
    # but that would require Gemini to read the PDF, which is fine.
    entry = TextEntry.objects.get(id=entry_id)
    # Option 1: use Gemini to read the PDF directly
    result = summarize(
        file_bytes=pdf_bytes,
        mime_type='application/pdf',
        language=entry.target_language
    )
    # Store results
    parts = []
    if result.get("summary"):
        parts.append("[Summary]\n" + result["summary"])
    parts.append("[Bengali Translation]\n" + result["translation"])
    if result.get("simplified"):
        parts.append("[Simplified Bengali]\n" + result["simplified"])
    entry.original_text = result.get("source_text", '')
    entry.summary = "\n\n".join(parts)
    entry.quality_flag = result.get('quality_flag', False)
    entry.flag_reason = result.get('flag_reason', '')
    entry.save()