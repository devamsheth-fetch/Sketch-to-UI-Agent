"""
core/workflow.py
---------------------
The core LangGraph workflow (the "LLM Workflow"). 
This module is agnostic to how it's called (uAgents, CLI, API).
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, Dict, Optional

from core.state import AgentState
from core.logic import llm_graph

logger = logging.getLogger(__name__)


class LLMWorkflow:
    """
    A modular interface for the LangGraph-powered AI workflow.
    
    This class manages the interaction with the underlying StateGraph, 
    including handling session persistence via thread_ids.
    """

    def __init__(self):
        self._graph = llm_graph
        self._thread_ids: Dict[str, str] = {}

    async def run(
        self,
        user_id: str,
        project_name: str,
        image_b64: str = "",
        image_url: str = "",
        analysis_text: str = "",
        text_feedback: str = "",
        session_id: str = "default",
        reset_memory: bool = False,
        project_path: str = "",
        progress_callback = None,
    ) -> Dict[str, Any]:
        """
        Invoke the agent's thinking process.

        Parameters
        ----------
        user_id : str
            Unique identifier for the user (sender address).
        project_name : str
            Name of the project to create/update.
        image_b64 : str
            Base64 wireframe input.
        image_url : str
            Remote URL of the wireframe image.
        analysis_text : str
            AI-generated description of the wireframe (from ASI1).
        text_feedback : str
            Textual instructions for the agent.
        session_id : str
            Unique ID to persist state across multiple turns.
        """
        # 1. Start with the core identifying fields
        initial_input: Dict[str, Any] = {
            "user_id": user_id,
            "project_name": project_name,
            "project_path": project_path,
        }

        # 2. Only add non-empty fields to avoid overwriting existing state in the checkpoint
        if text_feedback:
            initial_input["user_feedback"] = [text_feedback]
        if image_b64:
            initial_input["original_image"] = image_b64
        if image_url:
            initial_input["image_url"] = image_url
        if analysis_text:
            initial_input["analysis_text"] = analysis_text

        # 3. Handle 'Initial Run' defaults ONLY if memory is reset or doesn't exist
        # We also enforce that core identifiers (user_id, project_name) always OVERWRITE 
        # any history to prevent "Mem-Staining" where an old failed session re-injects 'untitled'.
        thread_key = session_id
        is_fresh = reset_memory or thread_key not in self._thread_ids
        
        if is_fresh:
            self._thread_ids[thread_key] = f"{thread_key}_{uuid.uuid4().hex}"
            # Populate defaults for a fresh start
            initial_input.update({
                "iteration_count": 0,
                "current_code": {"src/App.jsx": "", "src/index.css": ""},
                "ui_scene_graph": {},
                "planned_structure": [],
                "compilation_errors": [],
                "critique_feedback": "",
                "debug_notes": "",
                "current_screenshot": "",
                "__passed__": False,
            })

        config = {"configurable": {"thread_id": self._thread_ids[thread_key]}}

        logger.info(f"[LLMWorkflow] Thinking for project '{project_name}' (Thread: {self._thread_ids[thread_key]}) with keys: {list(initial_input.keys())}")
        try:
            if progress_callback:
                # Initial feedback
                await progress_callback("🚀 **Starting Pipeline:** Designer is analyzing your request and drafting the UI Blueprint...")
                
                final_state = None
                async for event in self._graph.astream(initial_input, config=config, stream_mode="updates"):
                    for node_name, state_update in event.items():
                        if node_name == "designer_agent":
                            await progress_callback("✅ **Designer** finished drafting the UI Blueprint. ➔ 👨‍💻 **Next:** Coder starting Phase 1 (Planning)...")
                        elif node_name == "coder_agent":
                            current_state = await self._graph.aget_state(config)
                            i_count = current_state.values.get("iteration_count", 0) + 1
                            await progress_callback(f"✅ **Coder** finished writing components (Iter {i_count}). ➔ 🔍 **Next:** Running Dependency Tracker...")
                        elif node_name == "dependency_tracker":
                            errors = state_update.get("dependency_errors", [])
                            if errors:
                                await progress_callback(f"⚠️ **Tracker** caught {len(errors)} missing imports. ➔ 👨‍💻 **Next:** Returning to Coder for fixes...")
                            else:
                                await progress_callback("✅ **Tracker** verified all file dependencies. ➔ 🔎 **Next:** Critic performing visual & logic review...")
                        elif node_name == "critic_agent":
                            passed = state_update.get("__passed__", False)
                            comp_errs = state_update.get("compilation_errors", [])
                            if passed:
                                await progress_callback("🎉 **Critic** approved the build design and code! ➔ 📦 **Next:** UI is ready for you.")
                            else:
                                next_hint = state_update.get("next_step", "coder")
                                target = "Designer for structural changes" if next_hint == "designer" else "Coder for revision"
                                msg = f"🔎 **Critic** found issues. "
                                if comp_errs: msg += f"({len(comp_errs)} compilation errors) "
                                msg += f"➔ 🕒 **Next:** Returning to {target}..."
                                await progress_callback(msg)
                                
                    final_state = state_update
                # To ensure we return the full accumulated state, not just the last node's diff:
                state_snapshot = await self._graph.aget_state(config)
                return state_snapshot.values
            else:
                # Fallback to standard invoke if no callback provided
                final_state = await self._graph.ainvoke(initial_input, config=config)
                # Merge initial input into result if they aren't there
                res = {**initial_input, **final_state}
                logger.info(f"[LLMWorkflow] Thinking complete. Final keys: {list(res.keys())}")
                return res
                
        except Exception as exc:
            logger.error(f"[LLMWorkflow] Error during execution: {exc}")
            raise
