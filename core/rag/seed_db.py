"""
core/rag/seed_db.py
-------------------
Syncing script to populate ChromaDB with UI patterns from pattern_store.py.
Run this whenever pattern_store.py is updated.
"""
import logging
import sys
import os

# Ensure local imports work
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from core.rag.pattern_store import PATTERN_LIBRARY, ROLE_ALIASES
from core.rag.chroma_store import get_chroma_client, embedding_func

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def seed():
    """Sync all patterns from PATTERN_LIBRARY into ChromaDB."""
    client = get_chroma_client()

    # Reset collection for fresh sync of latest patterns
    try:
        client.delete_collection("ui_patterns")
        logger.info("[Seed] Old collection cleared. Rebuilding fresh...")
    except Exception as e:
        logger.warning(f"[Seed] Could not delete collection (may not exist yet): {e}")

    collection = client.get_or_create_collection(
        name="ui_patterns",
        embedding_function=embedding_func
    )

    ids = []
    documents = []
    metadatas = []

    for key, code in PATTERN_LIBRARY.items():
        # Build alias list so the embedding document is semantically rich
        aliases = [r for r, k in ROLE_ALIASES.items() if k == key]
        alias_str = ", ".join(aliases)

        ids.append(key)
        # The 'document' field is what gets embedded for semantic search.
        documents.append(f"ROLE: {key} (Aliases: {alias_str})\nCODE:\n{code}")
        metadatas.append({"role": key, "aliases": alias_str})
        logger.info(f"[Seed]  → Queuing: '{key}' | aliases: {alias_str}")

    if ids:
        logger.info(f"[Seed] Upserting {len(ids)} patterns into ChromaDB...")
        # Use upsert so re-runs never fail on duplicate IDs
        collection.upsert(
            ids=ids,
            documents=documents,
            metadatas=metadatas
        )
        logger.info(f"[Seed] ✅ Done. {len(ids)} patterns indexed.")
    else:
        logger.warning("[Seed] ⚠️ PATTERN_LIBRARY is empty. Nothing seeded.")

if __name__ == "__main__":
    seed()
