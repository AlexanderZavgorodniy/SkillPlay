from __future__ import annotations

from io import BytesIO

from pypdf import PdfReader


SUPPORTED_EXTENSIONS = {".txt", ".md", ".pdf"}


def extract_text_from_bytes(filename: str, data: bytes) -> str:
    name = (filename or "").lower()
    if name.endswith(".pdf"):
        return _extract_pdf(data)
    if name.endswith(".txt") or name.endswith(".md") or not name:
        return data.decode("utf-8", errors="ignore").strip()
    raise ValueError("Поддерживаются только .txt, .md и .pdf")


def _extract_pdf(data: bytes) -> str:
    reader = PdfReader(BytesIO(data))
    parts: list[str] = []
    for page in reader.pages:
        text = page.extract_text() or ""
        if text.strip():
            parts.append(text.strip())
    content = "\n\n".join(parts).strip()
    if not content:
        raise ValueError("Не удалось извлечь текст из PDF (возможно, скан без OCR).")
    return content


def normalize_material_text(text: str, max_chars: int = 12000) -> str:
    cleaned = "\n".join(line.rstrip() for line in text.replace("\r\n", "\n").split("\n"))
    cleaned = cleaned.strip()
    if len(cleaned) > max_chars:
        cleaned = cleaned[:max_chars] + "\n\n[...текст обрезан для MVP...]"
    return cleaned
