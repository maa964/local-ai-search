"""FastAPI application entry point."""

import logging
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import database as db
from app.faiss_store import reload_cached_index
from app.indexer import index_directory_async
from app.search import hybrid_search

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(title="Local AI Search", version="1.0.0")

WEB_DIR = Path(__file__).parent.parent / "web"


# ---------------------------------------------------------------------------
# Startup
# ---------------------------------------------------------------------------


@app.on_event("startup")
async def startup():
    db.init_db()
    reload_cached_index()
    logger.info("App started. Vector index loaded.")


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------


class IndexRequest(BaseModel):
    directory: str = Field(..., description="Absolute or relative path to index")


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)
    top_n: int = Field(10, ge=1, le=50)


# ---------------------------------------------------------------------------
# API routes
# ---------------------------------------------------------------------------


@app.post("/index")
async def index_endpoint(req: IndexRequest):
    """Trigger indexing of a directory."""
    try:
        result = await index_directory_async(req.directory)
        # refresh cached FAISS index so searches see new vectors immediately
        reload_cached_index()
        return result
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.exception("Indexing error: %s", e)
        raise HTTPException(status_code=500, detail=f"Indexing failed: {e}")


@app.post("/search")
async def search_endpoint(req: SearchRequest):
    """Hybrid vector+BM25 search."""
    try:
        results = hybrid_search(req.query, top_n=req.top_n)
        return {
            "query": req.query,
            "count": len(results),
            "results": [
                {
                    "filename": r.filename,
                    "file_path": r.file_path,
                    "extension": r.extension,
                    "snippet": r.snippet,
                    "score": r.score,
                    "chunk_index": r.chunk_index,
                }
                for r in results
            ],
        }
    except Exception as e:
        logger.exception("Search error: %s", e)
        raise HTTPException(status_code=500, detail=f"Search failed: {e}")


@app.get("/files")
async def list_files():
    """List all indexed files."""
    try:
        rows = db.get_all_files()
        return {
            "count": len(rows),
            "files": [dict(r) for r in rows],
        }
    except Exception as e:
        logger.exception("List files error: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/stats")
async def stats():
    from app.faiss_store import get_cached_index

    index = get_cached_index()
    return {
        "total_chunks": db.get_chunk_count(),
        "total_vectors": index.ntotal,
        "total_files": len(db.get_all_files()),
    }


# ---------------------------------------------------------------------------
# UI routes
# ---------------------------------------------------------------------------


@app.get("/", response_class=HTMLResponse)
async def root():
    html = (WEB_DIR / "index.html").read_text()
    return HTMLResponse(content=html)


@app.get("/search", response_class=HTMLResponse)
async def search_ui():
    html = (WEB_DIR / "search.html").read_text()
    return HTMLResponse(content=html)
