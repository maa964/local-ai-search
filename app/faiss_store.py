"""FAISS index persistence helpers."""

import logging
from functools import lru_cache
from pathlib import Path

import faiss
import numpy as np

logger = logging.getLogger(__name__)

INDEX_PATH = Path(__file__).parent.parent / "data" / "faiss.index"
EMBEDDING_DIM = 384  # all-MiniLM-L6-v2


def _build_new_index() -> faiss.Index:
    # IndexFlatIP works with normalized vectors (cosine similarity)
    index = faiss.IndexFlatIP(EMBEDDING_DIM)
    logger.info("Created new FAISS index (dim=%d)", EMBEDDING_DIM)
    return index


def get_index() -> faiss.Index:
    INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    if INDEX_PATH.exists():
        try:
            index = faiss.read_index(str(INDEX_PATH))
            logger.info("Loaded FAISS index (%d vectors)", index.ntotal)
            return index
        except Exception as e:
            logger.warning("Failed to load FAISS index, rebuilding: %s", e)
    return _build_new_index()


def save_index(index: faiss.Index) -> None:
    INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(INDEX_PATH))
    logger.info("Saved FAISS index (%d vectors) → %s", index.ntotal, INDEX_PATH)


# Cached singleton for the running server
_cached_index: faiss.Index | None = None


def get_cached_index() -> faiss.Index:
    global _cached_index
    if _cached_index is None:
        _cached_index = get_index()
    return _cached_index


def reload_cached_index() -> faiss.Index:
    global _cached_index
    _cached_index = get_index()
    return _cached_index
