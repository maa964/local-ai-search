"""Embedding model wrapper (sentence-transformers)."""

import logging
from functools import lru_cache

import numpy as np
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)

MODEL_NAME = "all-MiniLM-L6-v2"  # fast, 384-dim, good multilingual quality


@lru_cache(maxsize=1)
def get_model() -> SentenceTransformer:
    logger.info("Loading embedding model: %s", MODEL_NAME)
    model = SentenceTransformer(MODEL_NAME)
    logger.info("Embedding model loaded.")
    return model


def embed_texts(texts: list[str], batch_size: int = 64) -> np.ndarray:
    """Return float32 embeddings of shape (N, D)."""
    if not texts:
        return np.empty((0, 384), dtype=np.float32)
    try:
        model = get_model()
        vectors = model.encode(
            texts,
            batch_size=batch_size,
            show_progress_bar=False,
            normalize_embeddings=True,
            convert_to_numpy=True,
        )
        return vectors.astype(np.float32)
    except Exception as e:
        logger.exception("Embedding generation failed: %s", e)
        raise


def embed_query(query: str) -> np.ndarray:
    """Return float32 vector of shape (1, D)."""
    return embed_texts([query])
