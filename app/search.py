"""Hybrid search: vector (FAISS) + BM25, score fusion."""

import logging
import math
from dataclasses import dataclass, field

import numpy as np
from rank_bm25 import BM25Okapi

from app import database as db
from app.embeddings import embed_query
from app.faiss_store import get_cached_index

logger = logging.getLogger(__name__)

VECTOR_WEIGHT = 0.6
BM25_WEIGHT = 0.4
TOP_K = 20  # candidates before re-ranking


@dataclass
class SearchResult:
    file_path: str
    filename: str
    extension: str
    snippet: str
    score: float
    chunk_index: int


def _truncate_snippet(text: str, max_len: int = 300) -> str:
    text = text.strip().replace("\n", " ")
    return text[:max_len] + "…" if len(text) > max_len else text


# ---------------------------------------------------------------------------
# Vector search
# ---------------------------------------------------------------------------


def vector_search(query: str, top_k: int = TOP_K) -> dict[int, float]:
    """Return {faiss_id: score} from cosine similarity search."""
    index = get_cached_index()
    if index.ntotal == 0:
        return {}
    q_vec = embed_query(query)  # shape (1, D)
    k = min(top_k, index.ntotal)
    distances, indices = index.search(q_vec, k)
    results: dict[int, float] = {}
    for dist, idx in zip(distances[0], indices[0]):
        if idx >= 0:
            results[int(idx)] = float(dist)  # already cosine sim (normalized)
    return results


# ---------------------------------------------------------------------------
# BM25 search
# ---------------------------------------------------------------------------


def bm25_search(query: str, all_chunks: list, top_k: int = TOP_K) -> dict[int, float]:
    """Return {faiss_id: score} using BM25Okapi over all chunks."""
    if not all_chunks:
        return {}

    tokenized = [str(c["text"]).lower().split() for c in all_chunks]
    bm25 = BM25Okapi(tokenized)
    q_tokens = query.lower().split()
    raw_scores = bm25.get_scores(q_tokens)

    max_score = raw_scores.max() if raw_scores.max() > 0 else 1.0
    norm_scores = raw_scores / max_score

    results: dict[int, float] = {}
    # sort descending, take top_k
    ranked = np.argsort(norm_scores)[::-1][:top_k]
    for i in ranked:
        faiss_id = all_chunks[i]["faiss_id"]
        if faiss_id is not None:
            results[int(faiss_id)] = float(norm_scores[i])
    return results


# ---------------------------------------------------------------------------
# Hybrid fusion
# ---------------------------------------------------------------------------


def hybrid_search(query: str, top_n: int = 10) -> list[SearchResult]:
    all_chunks = db.get_all_chunks()
    if not all_chunks:
        logger.info("No chunks in DB — index some files first.")
        return []

    vec_scores = vector_search(query, top_k=TOP_K)
    bm25_scores = bm25_search(query, all_chunks, top_k=TOP_K)

    # union of candidate faiss_ids
    candidate_ids = set(vec_scores) | set(bm25_scores)

    fused: dict[int, float] = {}
    for fid in candidate_ids:
        v = vec_scores.get(fid, 0.0) * VECTOR_WEIGHT
        b = bm25_scores.get(fid, 0.0) * BM25_WEIGHT
        fused[fid] = v + b

    # sort by combined score
    ranked_ids = sorted(fused, key=lambda x: fused[x], reverse=True)[:top_n]

    # fetch metadata from DB
    chunk_rows = db.get_chunks_by_faiss_ids(ranked_ids)
    row_by_fid: dict[int, dict] = {dict(r)["faiss_id"]: dict(r) for r in chunk_rows}

    results: list[SearchResult] = []
    for fid in ranked_ids:
        row = row_by_fid.get(fid)
        if not row:
            continue
        results.append(
            SearchResult(
                file_path=row["path"],
                filename=row["filename"],
                extension=row["extension"],
                snippet=_truncate_snippet(row["text"]),
                score=round(fused[fid], 4),
                chunk_index=row["chunk_index"],
            )
        )

    return results
