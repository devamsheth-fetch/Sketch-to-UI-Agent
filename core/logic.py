"""
core/logic.py
------------------
Assembles the agent's "thinking process" (LangGraph StateGraph).

Node naming convention:
  *_agent  →  LLM-powered sub-agents (think, plan, write, evaluate)
              Renderer is an internal tool of critic_agent, not a graph node.
"""

from __future__ import annotations

import os
from typing import Literal

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from core.state import AgentState
from core.skill_agents import (
    designer_skill,
    coder_skill,
    critic_skill,
)
from core.skill_agents.writer import writer_skill
from core.skill_agents.dependency_tracker import dependency_tracker_skill
from core.lint_gate import lint_gate_skill

# How many total retry cycles to allow across the whole pipeline.
MAX_ITERATIONS = int(os.getenv("MAX_ITERATIONS", "5"))


# ---------------------------------------------------------------------------
# Conditional routing (Decision making)
# ---------------------------------------------------------------------------

def _route_after_critic(
    state: AgentState,
) -> Literal["coder_agent", "designer_agent", "__end__"]:
    """
    Return '__end__' if the critic passed OR we've hit the iteration cap.
    Otherwise route back to the coder OR designer based on the critic's hint.
    """
    passed: bool = state.get("__passed__", False)
    iteration: int = state.get("iteration_count", 0)
    next_hint: str = state.get("next_step", "coder")

    if passed:
        return "__end__"
    
    if (iteration + 1) >= MAX_ITERATIONS:
        # Final failure: Stop and report what we have, but leave passed=False
        return "__end__"
    
    if next_hint == "designer":
        return "designer_agent"
    
    return "coder_agent"


def _route_after_dependency(
    state: AgentState,
) -> Literal["critic_agent", "increment_node"]:
    """
    If the dependency tracker caught missing files, fail fast directly to the next iteration.
    Otherwise, proceed to the heavy visual Critic node.
    """
    errors = state.get("dependency_errors", [])
    if errors:
        return "increment_node"
    return "critic_agent"


def _increment_iteration(state: AgentState) -> dict[str, int]:
    """Thin passthrough that bumps the global iteration counter."""
    return {"iteration_count": state.get("iteration_count", 0) + 1, "lint_retry_count": 0}

def _increment_lint_retry(state: AgentState) -> dict[str, int]:
    """Bumps the local lint/dep retry counter without affecting global budget."""
    return {"lint_retry_count": state.get("lint_retry_count", 0) + 1}


# ---------------------------------------------------------------------------
# Thinking Process Assembly
# ---------------------------------------------------------------------------

def build_llm_graph() -> StateGraph:
    builder = StateGraph(AgentState)

    # ── LLM Sub-Agents ──────────────────────────────────────────────────────
    builder.add_node("designer_agent", designer_skill)       # UI Architect
    builder.add_node("coder_agent",    coder_skill)          # Frontend Eng
    builder.add_node("writer_agent",   writer_skill)         # Physical File Sink
    builder.add_node("lint_gate",      lint_gate_skill)      # Deterministic Fast-Fail
    builder.add_node("dependency_tracker", dependency_tracker_skill) # Fast Graph AST Check
    builder.add_node("critic_agent",   critic_skill)         # QA + Debugger

    # ── Utility ─────────────────────────────────────────────────────────────
    builder.add_node("increment_node", _increment_iteration)
    builder.add_node("lint_retry_node", _increment_lint_retry)

    # ── Pipeline ─────────────────────────────────────────────────────────────
    builder.add_edge("designer_agent", "coder_agent")
    
    # After Coder, always Sink to Disk before any logic checks
    builder.add_edge("coder_agent",    "writer_agent")
    builder.add_edge("writer_agent",   "lint_gate")

    # Lint gate: free retry on syntax errors (up to 3 times)
    def _route_after_lint(state: AgentState) -> Literal["lint_retry_node", "dependency_tracker"]:
        if state.get("_lint_failed") and state.get("lint_retry_count", 0) < 3:
            return "lint_retry_node"
        return "dependency_tracker"

    builder.add_conditional_edges(
        "lint_gate",
        _route_after_lint,
        {
            "lint_retry_node": "lint_retry_node", 
            "dependency_tracker": "dependency_tracker"
        }
    )

    # Dependency check: free retry if possible, else critic
    def _route_after_dependency(state: AgentState) -> Literal["critic_agent", "lint_retry_node"]:
        errors = state.get("dependency_errors", [])
        if errors and state.get("lint_retry_count", 0) < 3:
            return "lint_retry_node"
        return "critic_agent"

    builder.add_conditional_edges(
        "dependency_tracker",
        _route_after_dependency,
        {
            "critic_agent": "critic_agent",
            "lint_retry_node": "lint_retry_node",
        },
    )

    # After a "Free Retry" increment, go back to Coder -> Then sync -> Then Check again
    builder.add_edge("lint_retry_node", "coder_agent")

    # critic_agent decides: done ✅  or  retry 🔄 (Coder or Designer)
    builder.add_conditional_edges(
        "critic_agent",
        _route_after_critic,
        {
            "__end__":    END,
            "coder_agent": "increment_node",
            "designer_agent": "increment_node",
        },
    )

    # After global increment, decide agent based on last critic decision
    def _route_after_increment(state: AgentState) -> Literal["coder_agent", "designer_agent"]:
        ns = state.get("next_step", "coder")
        if ns == "designer": return "designer_agent"
        return "coder_agent"

    builder.add_conditional_edges(
        "increment_node",
        _route_after_increment,
        {
            "coder_agent": "coder_agent",
            "designer_agent": "designer_agent"
        }
    )

    builder.set_entry_point("designer_agent")
    return builder


# Compile once with a MemorySaver for persistent session state.
_checkpointer = MemorySaver()
llm_graph = build_llm_graph().compile(checkpointer=_checkpointer)
