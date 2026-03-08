"""File indexer: scan → extract text → chunk → embed → store."""

import asyncio
import logging
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import faiss
import numpy as np

from app import database as db
from app.embeddings import embed_texts
from app.faiss_store import get_index, save_index

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {".md", ".txt", ".py", ".js", ".ts", ".pdf"}
CHUNK_SIZE = 500
CHUNK_OVERLAP = 100
MAX_WORKERS = min(4, (os.cpu_count() or 2))


# ---------------------------------------------------------------------------
# Text extraction
# ---------------------------------------------------------------------------


def _extract_text_from_file(path: Path) -> str:
    ext = path.suffix.lower()
    if ext == ".pdf":
        return _extract_pdf(path)
    # plaintext / code / markdown
    for encoding in ("utf-8", "latin-1", "cp932"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"Cannot decode text from {path}")


def _extract_pdf(path: Path) -> str:
    try:
        from pdfminer.high_level import extract_text

        text = extract_text(str(path))
        if not text or not text.strip():
            logger.warning("PDF extracted empty text: %s", path)
        return text or ""
    except Exception as e:
        logger.error("PDF parse failed %s: %s", path, e)
        raise


# ---------------------------------------------------------------------------
# Chunking
# ---------------------------------------------------------------------------


def chunk_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    if not text.strip():
        return []
    words = text.split()
    chunks: list[str] = []
    start = 0
    while start < len(words):
        end = start + size
        chunk = " ".join(words[start:end])
        chunks.append(chunk)
        if end >= len(words):
            break
        start += size - overlap
    return chunks


# ---------------------------------------------------------------------------
# Single-file indexing
# ---------------------------------------------------------------------------


def index_file(file_path: Path, faiss_index: faiss.Index, next_faiss_id: int) -> int:
    """Index one file; returns new next_faiss_id."""
    path_str = str(file_path)
    try:
        text = _extract_text_from_file(file_path)
    except Exception as e:
        logger.error("Read failed %s: %s", file_path, e)
        return next_faiss_id

    chunks = chunk_text(text)
    if not chunks:
        logger.debug("No chunks for %s", file_path)
        return next_faiss_id

    try:
        vectors = embed_texts(chunks)
    except Exception as e:
        logger.error("Embedding failed %s: %s", file_path, e)
        return next_faiss_id

    file_id = db.upsert_file(
        path=path_str,
        filename=file_path.name,
        extension=file_path.suffix.lower(),
        size=file_path.stat().st_size,
    )

    faiss_ids = list(range(next_faiss_id, next_faiss_id + len(chunks)))
    faiss_index.add(vectors)

    chunk_rows = [
        {
            "file_id": file_id,
            "chunk_index": i,
            "text": chunks[i],
            "faiss_id": faiss_ids[i],
        }
        for i in range(len(chunks))
    ]
    db.insert_chunks(chunk_rows)

    logger.info("Indexed %s → %d chunks (faiss %d–%d)", file_path.name, len(chunks), faiss_ids[0], faiss_ids[-1])
    return next_faiss_id + len(chunks)


# ---------------------------------------------------------------------------
# Directory scanning
# ---------------------------------------------------------------------------


def scan_files(directory: Path) -> list[Path]:
    files: list[Path] = []
    for p in directory.rglob("*"):
        if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS:
            # skip hidden / venv / node_modules
            parts = p.parts
            if any(part.startswith(".") or part in ("node_modules", "__pycache__", "venv", ".venv") for part in parts):
                continue
            files.append(p)
    return files


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def index_directory(directory: str | Path) -> dict:
    directory = Path(directory).resolve()
    if not directory.exists():
        raise FileNotFoundError(f"Directory not found: {directory}")

    db.init_db()
    faiss_index = get_index()
    next_faiss_id = faiss_index.ntotal

    files = scan_files(directory)
    logger.info("Found %d files in %s", len(files), directory)

    indexed = 0
    errors = 0
    for fp in files:
        try:
            new_id = index_file(fp, faiss_index, next_faiss_id)
            if new_id > next_faiss_id:
                indexed += 1
                next_faiss_id = new_id
        except Exception as e:
            logger.error("Unexpected error indexing %s: %s", fp, e)
            errors += 1

    save_index(faiss_index)
    logger.info("Done. indexed=%d errors=%d total_vectors=%d", indexed, errors, faiss_index.ntotal)
    return {"indexed": indexed, "errors": errors, "total_vectors": faiss_index.ntotal}


async def index_directory_async(directory: str | Path) -> dict:
    loop = asyncio.get_event_loop()
    with ThreadPoolExecutor(max_workers=1) as pool:
        return await loop.run_in_executor(pool, index_directory, directory)
