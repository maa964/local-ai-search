#!/usr/bin/env python3
"""
CLI script to index a local directory.

Usage:
    python scripts/index_folder.py [DIRECTORY]

DIRECTORY defaults to the current working directory.
"""

import logging
import sys
from pathlib import Path

# ensure project root is on sys.path so `app.*` can be imported
sys.path.insert(0, str(Path(__file__).parent.parent))

from app import database as db
from app.indexer import index_directory

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("index_folder")


def main():
    target = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd()

    if not target.exists():
        logger.error("Directory not found: %s", target)
        sys.exit(1)

    logger.info("=== Local AI Search — Indexer ===")
    logger.info("Target: %s", target)

    try:
        db.init_db()
        result = index_directory(target)
        print(
            f"\n✅ Indexing complete!\n"
            f"   Indexed files : {result['indexed']}\n"
            f"   Errors        : {result['errors']}\n"
            f"   Total vectors : {result['total_vectors']}\n"
        )
    except Exception as e:
        logger.exception("Indexing failed: %s", e)
        sys.exit(1)


if __name__ == "__main__":
    main()
