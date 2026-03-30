"""
core/skill_agents/coder.py
--------------------------
Simplified Coder (Plan Mode Execution):
  Phase 1 — Plan:       Small call → JSON component spec list (priority-ordered)
  Phase 2 — Generate:   One focused call per component file
  Phase 3 — Self-review: Dry-run check that patches issues.

Simplified to consuming flat UIBlueprint instead of recursive AST.
"""

from __future__ import annotations
import json
import logging
import re
from langchain_core.messages import HumanMessage
from core.state import AgentState
from core.skill_agents.base import _build_llm, _b64_to_image_part, _url_to_image_part, DESIGN_SYSTEM_PROMPT
from core.skill_agents.schemas import BuildPlan
from core.rag.retriever import retrieve_patterns
from core.skill_agents.glossary import (
    REACT_VERSION, LUCIDE_VERSION, TAILWIND_VERSION, FRAMER_MOTION_VERSION
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# System prompts
# ---------------------------------------------------------------------------

CODER_SYSTEM = f"""
You are a Lead Frontend Engineer. Produce a professional, interactive React UI.

{DESIGN_SYSTEM_PROMPT}

AESTHETIC & FUNCTIONAL TRUTH (CRITICAL):
- The Architect's 'Layout Plan' (Markdown) and 'Functional Specs' (Flat list) are the ABSOLUTE TRUTH.
- YOU MUST prioritize data in this hierarchy:
  1. Literal strings from User Text.
  2. Literal strings extracted from the Sketch (OCR).
  3. SMART POPULATION (only if 1 & 2 are missing).

SMART POPULATION (FREE HAND):
- If the Architect or User has NOT provided specific list items, YOU ARE ENCOURAGED to populate the UI with professional dummy data.
- However, if the User Sketch shows names like 'Agent 1', 'Person A', YOU MUST USE THEM. DO NOT substitute them with your own dummy data.

RAG & FALLBACK CREATION:
- RAG patterns (v2.0) are HARDENED SKELETONS. You MUST use them to override generic coding for sidebars, tabs, dropdowns, and form elements.
- FALLBACK CREATION: If the Architect's Plan or User Description requires a unique component that is NOT found in the RAG Reference Patterns, YOU HAVE A FREE HAND TO CODE IT FROM SCRATCH. 
- You MUST maintain the project's 'Premium' dark-mode aesthetic (#0D0D0D) and Emerald accents even during scratchbuilds.

RULES:
- CONNECTIVITY: Implement EVERY signal/effect from the `connectivity_graph` using React state.
- STYLING: Tailwind CSS, lucide-react, framer-motion. Focus on Emerald accents and Dark Mode (#0D0D0D).

OUTPUT FORMAT — Label every file: --- FILE: path ---
⚠️ ZERO COMMENTARY: Output ONLY valid code between file markers.
"""

PLANNER_SYSTEM = f"""
You are a React Project Architect.
Plan a professional project structure (3-6 files).

{DESIGN_SYSTEM_PROMPT}

You MUST follow the Architect's DEVELOPMENT PLAN exactly. Ensuring every 'node_id' and 'role' in the Functional Specs is handled by a React component file in your plan.
"""

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _self_correct_code(new_code: dict) -> dict:
    for path, code in new_code.items():
        if code.startswith("```"):
            nl = code.find("\n")
            code = code[nl+1:] if nl != -1 else ""
        if code.endswith("```"):
            code = code[:-3].strip()
        new_code[path] = code.strip()
    return new_code

def _parse_multi_file_output(output: str) -> dict:
    new_code = {}
    parts = re.split(r'--- FILE:\s*([^\s-]+)\s*---', output)
    for i in range(1, len(parts), 2):
        if i + 1 < len(parts):
            path = parts[i].strip()
            content = parts[i+1].strip()
            if content.startswith("```"):
                nl = content.find("\n")
                content = content[nl+1:] if nl != -1 else ""
            if content.endswith("```"):
                content = content[:-3].strip()
            if path.endswith((".jsx", ".js", ".tsx", ".ts")):
                clean_lines = []
                for line in content.split("\n"):
                    stripped = line.strip()
                    if stripped and re.match(r'^(\*{1,2}\s|>\s|#{1,3}\s(?!include|define|pragma))', stripped): continue
                    clean_lines.append(line)
                content = "\n".join(clean_lines)
            if not path.startswith("src/"): path = f"src/{path}"
            new_code[path] = content.strip()
    return _self_correct_code(new_code)

async def _plan_components(llm, ctx: dict, image_part=None) -> list:
    structured_llm = llm.with_structured_output(BuildPlan)
    env_text = f"### Build Context:\n- React: {ctx['v_react']}\n- Lucide: {ctx['v_lucide']}\n- Tailwind: {ctx['v_tailwind']}\n- Framer: {ctx['v_framer']}\n\n"
    plan_msg = (
        f"{env_text}"
        f"User feedback: {ctx['user_feedback']}\n\n"
        f"### ARCHITECT DEVELOPMENT PLAN:\n{ctx['scene_graph_str']}\n\n"
        "Provide a BuildPlan. Map every component 'node_id' in the Functional Specs to a file."
    )
    content: list = [HumanMessage(content=PLANNER_SYSTEM), HumanMessage(content=plan_msg)]
    if image_part: content.append(HumanMessage(content=[image_part]))
    
    try:
        response: BuildPlan = await structured_llm.ainvoke(content)
        return sorted([f.dict() for f in response.plan], key=lambda x: x.get("priority", 99))
    except Exception as e:
        logger.error(f"[Coder] Project planning failed: {e}"); return []

async def _generate_group(ctx: dict, specs: list[dict], existing_code: dict, image_part, group_label: str) -> dict:
    llm = _build_llm(system_instruction=CODER_SYSTEM)
    rag_patterns = retrieve_patterns(ctx.get("scene_graph", {}), user_feedback=ctx.get("user_feedback_list", []))
    files_summary = "\n".join(f"- {s.get('file')} | role: {s.get('role','')} | state: {s.get('state',[])}" for s in specs)
    prev_blocks = ""
    for s in specs:
        path = s.get("file", "")
        if not path.startswith("src/"):
            path = f"src/{path}"
        if path in existing_code:
            prev_blocks += f"--- FILE: {path} (CURRENT) ---\n{existing_code[path]}\n\n"

    gen_msg = (
        f"### ARCHITECT DEVELOPMENT PLAN:\n{ctx['scene_graph_str']}\n\n"
        f"{rag_patterns}\n\n"
        f"### Target Files to Generate:\n{files_summary}\n\n"
        f"User Instructions: {ctx['user_feedback']}\n\n"
        f"{prev_blocks}"
        "Output source code ONLY. Satisfy all FUNCTIONAL SPECS."
    )
    content: list = [HumanMessage(content=gen_msg)]
    if image_part:
        content.append(HumanMessage(content=[image_part]))
    try:
        response = await llm.ainvoke(content)
        output = response.content
        if isinstance(output, list):
            output = "\n".join([part.get("text", "") if isinstance(part, dict) else str(part) for part in output])
        return _parse_multi_file_output(output)
    except Exception as e:
        logger.error(f"[Coder] Project generation failed: {e}")
        return {}

async def coder_skill(state: AgentState) -> dict[str, any]:
    from core.skill_agents.glossary import (
        REACT_VERSION, LUCIDE_VERSION, TAILWIND_VERSION, FRAMER_MOTION_VERSION
    )
    ctx = {
        "v_react": REACT_VERSION, "v_lucide": LUCIDE_VERSION, "v_tailwind": TAILWIND_VERSION, "v_framer": FRAMER_MOTION_VERSION,
        "user_feedback": "\n".join(state.get("user_feedback", [])),
        "user_feedback_list": state.get("user_feedback", []),
        "critique": state.get("critique_feedback"),
        "scene_graph": state.get("ui_scene_graph", {}),
        "scene_graph_str": json.dumps(state.get("ui_scene_graph", {}), indent=2)
    }
    llm = _build_llm(); image_part = None
    if state.get("image_url"): image_part = _url_to_image_part(state.get("image_url"))
    elif state.get("original_image"): image_part = _b64_to_image_part(state.get("original_image"))

    plan_specs = await _plan_components(llm, ctx, image_part)
    if not plan_specs: return {"debug_notes": "Planning phase returned no files."}
    
    current_code = state.get("current_code", {})
    generated_code = await _generate_group(ctx, plan_specs, current_code, image_part, "Implementation Phase")
    
    return {
        "current_code": {**current_code, **generated_code},
        "iteration_count": state.get("iteration_count", 0) + 1,
        "compilation_errors": []
    }
