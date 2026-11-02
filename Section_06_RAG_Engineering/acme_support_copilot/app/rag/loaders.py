"""Loaders: turn every file format into the same shape — {"text": ..., "meta": {...}}.

Metadata comes from data/kb/manifest.json (title, category, audience, status, updated_at) plus what the
loader knows (source file, page). Chroma only accepts str, int, float or bool metadata — never None or lists.
"""

import json
import logging
import sqlite3
from pathlib import Path

import docx
import pymupdf
import trafilatura
from bs4 import BeautifulSoup

from app import llm
from app.rag import settings

log = logging.getLogger(__name__)

OCR_PROMPT = "Transcribe all the text in this scanned document exactly, line by line. Output only the text."


def ocr_image(png: bytes) -> str:
    """Read text from an image with a vision LLM (no Tesseract install needed)."""
    return llm.chat([llm.image_message(OCR_PROMPT, png, "image/png")], model=settings.OCR_MODEL, max_tokens=800).text


def load_pdf(path: Path, ocr: bool = True) -> list[dict]:
    """One document per page. Pages with no text layer (scans) go to OCR when a vision model is available."""
    docs = []
    with pymupdf.open(path) as pdf:
        for number, page in enumerate(pdf, start=1):
            text, method = page.get_text(), "text"
            if not text.strip():
                if not (ocr and llm.is_available(settings.OCR_MODEL)):
                    log.warning("%s page %d has no text layer and OCR is off — skipped", path.name, number)
                    continue
                text, method = ocr_image(page.get_pixmap(dpi=150).tobytes("png")), "ocr"
            docs.append({"text": text, "meta": {"page": number, "extraction": method}})
    return docs


def load_docx(path: Path) -> list[dict]:
    """Headings become Markdown '#' lines so the chunker can split on them."""
    lines = []
    for p in docx.Document(path).paragraphs:
        if not p.text.strip():
            continue
        level = p.style.name.removeprefix("Heading ") if p.style.name.startswith("Heading") else None
        lines.append(f"{'#' * int(level)} {p.text}" if level and level.isdigit() else p.text)
    return [{"text": "\n\n".join(lines), "meta": {"page": 0, "extraction": "text"}}]


def load_html(path: Path) -> list[dict]:
    """trafilatura keeps the main content and drops navigation and footers; BeautifulSoup is the fallback."""
    html = path.read_text()
    text = trafilatura.extract(html, include_tables=True, favor_recall=True)
    if not text:
        text = BeautifulSoup(html, "html.parser").get_text("\n")
    return [{"text": text, "meta": {"page": 0, "extraction": "text"}}]


def load_text(path: Path) -> list[dict]:
    return [{"text": path.read_text(), "meta": {"page": 0, "extraction": "text"}}]


def load_sqlite(path: Path) -> list[dict]:
    """One document per product row, written as a sentence so it embeds well."""
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)  # read-only
    con.row_factory = sqlite3.Row
    rows = con.execute("SELECT * FROM products ORDER BY sku").fetchall()
    con.close()
    docs = []
    for r in rows:
        warranty = f"{r['warranty_months']} months warranty" if r["warranty_months"] else "no warranty"
        text = (
            f"Product: {r['name']} (SKU {r['sku']}, category {r['category']}). Price: Rs {r['price_inr']:,}. "
            f"Return window: {r['return_window_days']} days. {warranty.capitalize()}. {r['description']}"
        )
        docs.append({"text": text, "meta": {"page": 0, "extraction": "database", "sku": r["sku"]}})
    return docs


LOADERS = {
    ".pdf": load_pdf,
    ".docx": load_docx,
    ".html": load_html,
    ".htm": load_html,
    ".txt": load_text,
    ".md": load_text,
    ".db": load_sqlite,
}


def load_file(path: Path, meta: dict, ocr: bool = True) -> list[dict]:
    loader = LOADERS.get(path.suffix.lower())
    if loader is None:
        raise ValueError(f"No loader for {path.suffix} files ({path.name})")
    docs = loader(path, ocr=ocr) if loader is load_pdf else loader(path)
    for d in docs:
        d["meta"] = {"source": path.name, **meta, **d["meta"]}
    return docs


def read_manifest(kb_dir: Path = settings.KB_DIR) -> dict[str, dict]:
    return json.loads((kb_dir / "manifest.json").read_text())


def load_kb(kb_dir: Path = settings.KB_DIR, ocr: bool = True) -> list[dict]:
    """Load every file listed in the manifest."""
    docs = []
    for name, meta in read_manifest(kb_dir).items():
        docs += load_file(kb_dir / name, meta, ocr=ocr)
    return docs
