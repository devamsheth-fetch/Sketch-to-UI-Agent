"""
core/skill_agents/writer.py
---------------------------
Deterministic "Sink" node for real-time file synchronization.
Writes current_code from AgentState to the physical project_path.
"""

import logging
import os
from pathlib import Path
from core.state import AgentState

logger = logging.getLogger(__name__)

def writer_skill(state: AgentState) -> dict:
    """
    Saturates the physical project directory with the code currently in AgentState.
    """
    project_path_str = state.get("project_path")
    current_code = state.get("current_code", {})
    
    if not project_path_str:
        logger.warning("[Writer] No project_path in state. Skipping sync.")
        return {}

    project_path = Path(project_path_str).resolve()
    
    if not current_code:
        logger.info("[Writer] No code to sync yet.")
        return {}

    try:
        # Create directory if missing (safety check)
        project_path.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"💾 [Writer] Syncing {len(current_code)} files to {project_path}")
        
        for rel_path, content in current_code.items():
            if not content:
                continue
            
            # rel_path is usually 'src/App.jsx', 'index.css', etc.
            # Clean up potential leading slash or 'src/' prefix duplication if any
            file_path = (project_path / rel_path).resolve()
            
            # Security: Ensure we are writing WITHIN the project folder
            if not str(file_path).startswith(str(project_path)):
                logger.warning(f"[Writer] Skipping potentially unsafe path: {rel_path}")
                continue
                
            file_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(content)
        
        logger.info("✅ [Writer] Sync complete.")
    except Exception as e:
        logger.error(f"❌ [Writer] Failed to sync files to disk: {e}")

    # The writer node is deterministic and doesn't change the AI's internal state
    return {}
