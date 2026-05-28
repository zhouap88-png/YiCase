"""从 SOW 文件提取纯文本。支持 PDF / DOCX / TXT / MD。"""
from pathlib import Path

from docx import Document
from pypdf import PdfReader


def extract_text(file_path: str, mime_type: str = "") -> str:
    path = Path(file_path)
    suffix = path.suffix.lower()

    if suffix == ".pdf" or "pdf" in mime_type:
        return _extract_pdf(path)
    if suffix == ".docx" or "wordprocessingml" in mime_type:
        return _extract_docx(path)
    if suffix in {".md", ".txt"} or mime_type.startswith("text/"):
        return path.read_text(encoding="utf-8", errors="replace")

    # fallback:尝试 UTF-8 文本读取
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except Exception as exc:
        raise ValueError(f"Unsupported file type: {suffix} ({mime_type})") from exc


def _extract_pdf(path: Path) -> str:
    reader = PdfReader(str(path))
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n\n".join(pages).strip()


def _extract_docx(path: Path) -> str:
    doc = Document(str(path))
    return "\n".join(p.text for p in doc.paragraphs if p.text.strip()).strip()
