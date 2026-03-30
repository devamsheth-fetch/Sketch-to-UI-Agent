"""
brain/skills/designer.py
-----------------------
Architect skill: produces a functional UIBlueprint (Plan Mode).
"""

from __future__ import annotations
import json
import logging
from langchain_core.messages import HumanMessage
from core.state import AgentState
from core.skill_agents.base import (
    _build_llm, 
    _b64_to_image_part, 
    _url_to_image_part,
    _get_project_dir,
    DESIGN_SYSTEM_PROMPT
)
from core.skill_agents.schemas import UIBlueprint

logger = logging.getLogger(__name__)

ARCHITECT_SYSTEM = f"""
You are a Senior UI/UX Architect. Produce a detailed DEVELOPMENT PLAN (Plan Mode) for the Coder.

{DESIGN_SYSTEM_PROMPT}

MANDATORY ROLE TAGS:
- 'sidebar': A vertical pane (left or right).
- 'main': The central workspace area.
- 'dropdown': Expandable menu with a search bar.
- 'tabs': Switchable content panels.
- 'chat-interface': Scrollable message list + input.
- 'help-me': A specialized sidebar with agent search + grid.
- 'selection-grid': A multi-option grid (e.g. 2x2 or 3x3).

PLAN MODE REQUIREMENTS:
1. LAYOUT PLAN: Markdown description of the 3-column structure. Define the exact 'visual signature' (e.g. 'Midnight blue with glassmorphism').
2. FUNCTIONAL SPECS: Flat list of SPECIFIC components to build. 
   - LABEL HIERARCHY (CRITICAL): 
     1. User Text (High Priority)
     2. Sketch/Wireframe Data (Medium Priority - perform visual OCR to extract literal strings like 'Agent 1', 'Person A')
     3. Intelligent Dummy Data (Last Resort - only if 1 & 2 are empty)
   - For every element, define its exact visual role and functional logic.
3. CONNECTIVITY: Map every interactive signal to its effect (e.g. 'source: help-me-btn' -> 'target: chat-interface' -> 'effect: update-room').

PROCESS:
1. IDENTIFY: Scan user feedback for labels and roles.
2. ANALYZE: Study the sketch for spatial regions.
3. OUTPUT: Produce the UIBlueprint JSON.
"""

async def designer_skill(state: AgentState) -> dict[str, any]:
    """Analyze the wireframe and produce a flat Blueprint for the Coder."""
    llm = _build_llm(system_instruction=ARCHITECT_SYSTEM).with_structured_output(UIBlueprint)
    
    # 1. Build message content
    feedback_text = "\n".join(f"- {f}" for f in state.get("user_feedback", [])[::-1])
    
    env_context = (
        f"### USER'S TEXT INSTRUCTIONS (PRIMARY TRUTH):\n{feedback_text or 'None'}\n\n"
        f"### Sketch / Wireframe / Screenshot:\n"
    )
    content_parts: list = [{"type": "text", "text": env_context}]

    image_url = state.get("image_url")
    image_b64 = state.get("original_image")
    if image_url: content_parts.append(_url_to_image_part(image_url))
    elif image_b64: content_parts.append(_b64_to_image_part(image_b64))

    # 2. Add history
    critique = state.get("critique_feedback")
    if critique:
        content_parts.append({"type": "text", "text": f"\n\n### Critique from QA:\n{critique}"})

    current_screenshot = state.get("current_screenshot")
    if current_screenshot:
        content_parts.append({"type": "text", "text": "\n\n### Current Build Preview:"})
        content_parts.append(_b64_to_image_part(current_screenshot))

    # 3. Call LLM
    try:
        blueprint: UIBlueprint = await llm.ainvoke([HumanMessage(content=content_parts)])
        
        # Format for state (Flattening the logic)
        scene_graph = {
            "layout_plan": blueprint.layout_plan,
            "functional_specs": [s.dict() for s in blueprint.functional_specs],
            "view_logic": blueprint.view_logic,
            "connectivity_graph": [e.dict() for e in blueprint.connectivity_graph],
        }
        
        # --- Log Summary ---
        logger.info(f"[Architect] 🏛️ Layout Plan Summary:\n{blueprint.layout_plan[:200]}...")


        return {
            "ui_scene_graph": scene_graph,
            "planned_structure": blueprint.planned_structure,
            "critique_feedback": "" 
        }
    except Exception as e:
        logger.error(f"[Architect] Blueprint synthesis failed: {e}")
        return {"debug_notes": f"Architect Error: {e}"}
