"""
core/rag/chroma_store.py
------------------------
Vector Database Store using ChromaDB.
Provides semantic search capabilities for UI patterns.
"""
import os
import logging
import chromadb
from chromadb.utils import embedding_functions

logger = logging.getLogger(__name__)

# Persistent storage directory
CHROMA_DATA_PATH = os.path.join(os.path.dirname(__file__), "chroma_data")

# Local embedding function (zero API cost)
# Note: Downloads 'all-MiniLM-L6-v2' (~80MB) on first use
embedding_func = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name="all-MiniLM-L6-v2"
)

def get_chroma_client():
    """Returns a persistent ChromaDB client."""
    return chromadb.PersistentClient(path=CHROMA_DATA_PATH)

def get_collection():
    """Returns the 'ui_patterns' collection, creating it if needed."""
    client = get_chroma_client()
    return client.get_or_create_collection(
        name="ui_patterns",
        embedding_function=embedding_func
    )

def query_patterns(query_text: str, n_results: int = 1) -> list[dict]:
    """Semantic search for UI patterns."""
    try:
        collection = get_collection()
        results = collection.query(
            query_texts=[query_text],
            n_results=n_results
        )
        
        # Flatten results into standard dicts
        patterns = []
        if results["documents"] and results["documents"][0]:
            for i in range(len(results["documents"][0])):
                patterns.append({
                    "id": results["ids"][0][i],
                    "document": results["documents"][0][i],
                    "metadata": results["metadatas"][0][i] if results["metadatas"] else {}
                })
        return patterns
    except Exception as e:
        logger.error(f"[ChromaStore] Query failed: {e}")
        return []
