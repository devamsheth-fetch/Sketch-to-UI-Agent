"""
core/rag/retriever.py
--------------------
Simplified Pattern Retriever:
  Stage 1 — Functional Role Search: Walk the Architect's flat list, query ChromaDB per role.
  Stage 2 — Prompt Breakdown Search: Break user's raw text into functional clauses,
             query ChromaDB per clause.
  Stage 3 — Alias Fallback: Direct ROLE_ALIASES dict lookup as a safety net.

Simplified to handle flat UIBlueprint instead of recursive AST.
"""
import logging
import re
from core.rag.pattern_store import PATTERN_LIBRARY, ROLE_ALIASES
from core.rag.chroma_store import query_patterns

logger = logging.getLogger(__name__)


def _extract_clauses(user_feedback: list[str]) -> list[str]:
    """Break user's prompt text into functional clauses."""
    if not user_feedback:
        return []

    full_text = " ".join(user_feedback)
    raw_clauses = re.split(r'[.,;]|\bon clicking\b|\bwhen\b|\band\b', full_text, flags=re.IGNORECASE)

    clauses = []
    seen = set()
    for clause in raw_clauses:
        c = clause.strip()
        if len(c.split()) >= 2 and c.lower() not in seen:
            seen.add(c.lower())
            clauses.append(c)

    logger.info(f"[Retriever] 📝 Prompt broken into {len(clauses)} clauses: {clauses}")
    return clauses


def _query_and_collect(query: str, seen_ids: set, matched_patterns: list) -> None:
    """Query ChromaDB with a text string and collect any new pattern results."""
    results = query_patterns(query, n_results=1)
    if results:
        p = results[0]
        doc = p["document"]
        p_id = p["id"]
        if p_id not in seen_ids:
            seen_ids.add(p_id)
            code_only = doc.split("CODE:\n", 1)[-1] if "CODE:\n" in doc else doc
            matched_patterns.append(f"### Pattern: {p_id}\n{code_only}")
            logger.info(f"[Retriever]   ✓ Matched '{p_id}' for query: '{query[:60]}'")


def retrieve_patterns(ui_scene_graph: dict, user_feedback: list[str] | None = None) -> str:
    """
    Simplified retrieval for flat UIBlueprint.
    Returns a formatted code block to inject into the Coder's prompt.
    """
    matched_patterns: list[str] = []
    seen_ids: set = set()

    # ── Stage 1: Collect Roles from Flat List ────────────────────────────────
    functional_specs = ui_scene_graph.get("functional_specs", [])
    roles = set()
    for spec in functional_specs:
        role = spec.get("role", "").lower()
        if role:
            roles.add(role)
    
    logger.info(f"[Retriever] 🔍 Functional roles identified: {roles}")

    # ── Stage 1.1: Exact Alias Lookup (Primary) ──────────────────────────────
    for role in sorted(roles):
        p_key = ROLE_ALIASES.get(role)
        if p_key and p_key in PATTERN_LIBRARY and p_key not in seen_ids:
            seen_ids.add(p_key)
            matched_patterns.append(f"### Pattern: {p_key}\n{PATTERN_LIBRARY[p_key]}")
            logger.info(f"[Retriever] 🔍 Stage 1 — Exact alias match: '{role}' -> '{p_key}'")

    # ── Stage 2: Role Semantic Search (Fallback) ──────────────────────────
    for role in sorted(roles):
        if role not in ROLE_ALIASES:
            _query_and_collect(role, seen_ids, matched_patterns)

    # ── Stage 3: Prompt Breakdown Search (Clause Search) ──────────────────────
    clauses = _extract_clauses(user_feedback or [])
    if clauses:
        logger.info(f"[Retriever] 🔍 Stage 3 — Querying {len(clauses)} prompt clauses...")
        for clause in clauses:
            _query_and_collect(clause, seen_ids, matched_patterns)

    if not matched_patterns:
        logger.info("[Retriever] ⚠️ No patterns matched. Building from scratch.")
        return ""

    logger.info(f"[Retriever] 🎯 Injected patterns: {seen_ids}")
    return (
        "\n\n### REFERENCE PATTERNS (Architectural Inspiration - Adapt Logic to Requirements):\n"
        + "\n---\n".join(matched_patterns)
    )
