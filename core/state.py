"""
brain/state.py
--------------
The "memory" of the agent: defining the state that flows through every skill.
"""

import operator
from typing import TypedDict, Annotated


def persist_non_empty(old: str | None, new: str | None) -> str:
    """A reducer that keeps the old value if the new one is empty/None."""
    if not new:
        return old or ""
    return new


def safe_add(old: list[str] | None, new: list[str] | None) -> list[str]:
    """A reducer that appends lists safely, handling None cases."""
    return (old or []) + (new or [])


class AgentState(TypedDict):
    """
    The shared state that flows through every skill in the agent's brain.

    Fields
    ------
    original_image : str
        Base64-encoded PNG/JPEG of the user's hand-drawn wireframe.
        Empty string if the session started from text only.
    user_feedback : list[str]
        Accumulated text instructions from the user (across iterations).
    current_code : str
        The latest HTML/JS/CSS produced by the coder skill.
    current_screenshot : str
        Base64-encoded PNG screenshot taken by the renderer skill.
    critique_feedback : str
        The textual critique from the critic skill to guide the next
        coder iteration.
    iteration_count : int
        How many cycles (coder-renderer-critic) have run so far.
    """

    original_image: Annotated[str, persist_non_empty]
    user_id: str
    project_name: str
    image_url: Annotated[str, persist_non_empty]
    analysis_text: str
    user_feedback: Annotated[list[str], operator.add]
    current_code: dict[str, str]  # map of filename (rel to src/) -> content
    ui_scene_graph: dict  # Hierarchical JSON blueprint of the UI
    planned_structure: list[str]  # List of file paths planned by the Designer
    current_screenshot: str
    compilation_errors: list[str]
    dependency_errors: list[str]
    critique_feedback: str
    iteration_count: int
    lint_retry_count: int      # Retries for deterministic gates (lint/dep) within a single global iteration
    debug_notes: str          # Summary written by the Debugger skill after fixing errors
    next_step: str            # "coder" or "designer" hint from Critic
    project_path: str          # Physical absolute path to the project directory
    __passed__: bool  # Internal flag for routing
