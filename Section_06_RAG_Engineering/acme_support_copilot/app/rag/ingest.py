"""Ingestion: load → clean → chunk → embed → store. Safe to re-run: unchanged chunks are skipped.

python -m app.rag.ingest              # index data/kb into index/chroma
python -m app.rag.ingest --rebuild    # delete the index and build it from scratch
"""

import argparse
import shutil
import time
from collections import Counter
from pathlib import Path

from app.rag import chunking, loaders, settings, store


def ingest(kb_dir: Path = settings.KB_DIR, col=None) -> dict:
    start = time.perf_counter()
    docs = loaders.load_kb(kb_dir)
    chunks = chunking.chunk_documents(docs)
    stats = store.upsert_chunks(chunks, col=col, keep_sources=set(loaders.read_manifest(kb_dir)))
    stats["chunks_per_source"] = dict(Counter(c["meta"]["source"] for c in chunks))
    stats["seconds"] = round(time.perf_counter() - start, 1)
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Index the Acme knowledge base")
    parser.add_argument("--rebuild", action="store_true", help="delete the index first")
    args = parser.parse_args()
    if args.rebuild:
        shutil.rmtree(settings.INDEX_DIR, ignore_errors=True)

    stats = ingest()
    for source, n in sorted(stats.pop("chunks_per_source").items()):
        print(f"  {n:3} chunks  {source}")
    print(f"added {stats['added']}, unchanged {stats['unchanged']}, deleted {stats['deleted']} "
          f"→ {stats['total']} chunks in {settings.INDEX_DIR} ({stats['seconds']}s)")  # fmt: skip


if __name__ == "__main__":
    main()
