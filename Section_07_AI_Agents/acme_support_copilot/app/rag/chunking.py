"""Cleaning and chunking. Every chunk keeps its document's metadata, plus its position in the document."""

import re

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.rag import settings

# Lines that appear on every page or every web page and carry no meaning (headers, footers, menus).
BOILERPLATE = [
    r"^Acme Retail Pvt Ltd · Help Centre$",
    r"· Page \d+ · acme\.example/help$",
    r"^© \d{4} Acme Retail",
    r"^Home \| Shop \| Help Centre",
]
_BOILERPLATE_RE = [re.compile(p) for p in BOILERPLATE]


def clean(text: str) -> str:
    """Drop boilerplate lines, join lines that a PDF broke mid-sentence, and tidy whitespace."""
    lines = [line.strip() for line in text.replace("\r", "").split("\n")]
    lines = [line for line in lines if not any(p.search(line) for p in _BOILERPLATE_RE)]
    text = "\n".join(lines)
    text = re.sub(r"(?<=[a-z,])\n(?=[a-z(])", " ", text)  # a line ending mid-sentence continues on the next
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def chunk_fixed(text: str, size: int = settings.CHUNK_SIZE, overlap: int = settings.CHUNK_OVERLAP) -> list[str]:
    """Cut every `size` characters, ignoring sentences. Simple, and often splits mid-word."""
    step = size - overlap
    return [text[i : i + size] for i in range(0, max(len(text) - overlap, 1), step)]


def chunk_recursive(text: str, size: int = settings.CHUNK_SIZE, overlap: int = settings.CHUNK_OVERLAP) -> list[str]:
    """Split on the biggest natural boundary that fits: headings, paragraphs, lines, sentences, words."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=size, chunk_overlap=overlap, separators=["\n#", "\n\n", "\n", ". ", " ", ""]
    )
    return splitter.split_text(text)


def chunk_documents(docs: list[dict], size: int = settings.CHUNK_SIZE, overlap: int = settings.CHUNK_OVERLAP):
    """Clean and chunk every document; each chunk gets the document's metadata and a chunk number."""
    chunks = []
    for doc in docs:
        for i, piece in enumerate(chunk_recursive(clean(doc["text"]), size, overlap)):
            if piece.strip():
                chunks.append({"text": piece.strip(), "meta": {**doc["meta"], "chunk": i}})
    return chunks
