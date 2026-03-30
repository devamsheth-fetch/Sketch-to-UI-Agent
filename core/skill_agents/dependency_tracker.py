"""
core/skill_agents/dependency_tracker.py
---------------------------------------
A fast graph-based validation node. Parses the Coder's generated code
to ensure all local ES6 imports exist in the `current_code` dictionary.
Short-circuits the pipeline back to the Coder if files are missing,
bypassing the heavy headless browser render.
"""

import re
import logging
from pathlib import Path
from core.state import AgentState

logger = logging.getLogger(__name__)

def _resolve_import_path(base_file: str, import_path: str) -> str:
    """Resolve a relative import path against the base file path."""
    # E.g., base_file: 'src/components/layout/Header.jsx'
    # import_path: '../cards/UserCard'
    base_dir = Path(base_file).parent
    resolved = (base_dir / import_path).resolve()
    
    # We must convert it back to a relative string that matches the dictionary keys (e.g. 'src/...')
    # Instead of full OS resolve involving C:/, we can just do simple path manipulation.
    parts = list(base_dir.parts)
    for part in import_path.split('/'):
        if part == '.':
            continue
        elif part == '..':
            if parts:
                parts.pop()
        else:
            parts.append(part)
            
    return "/".join(parts)

def dependency_tracker_skill(state: AgentState) -> dict:
    """Parse code for ES6 imports and build a virtual dependency graph."""
    current_code = state.get("current_code", {})
    if not current_code:
        return {"dependency_errors": []}

    errors = []
    
    # Regex to find ALL imports: local ("./App.css") or external ("lucide-react")
    import_pattern = r"(?:import|export)\s+(?:.*?from\s+)?['\"](.*?)['\"]"
    
    # Whitelisted external NPM libraries & scoped variations
    allowed_externals = {
        "react", "react-dom", "react-dom/client", 
        "lucide-react", "@lucide/react",
        "framer-motion", "framer-motion/dist/framer-motion",
        "clsx", "tailwind-merge"
    }
    
    for file_path, content in current_code.items():
        matches = re.finditer(import_pattern, content)
        for match in matches:
            raw_import = match.group(1)
            
            # External Library Check
            if not raw_import.startswith((".", "/")):
                # Check if it's a src-relative local import
                is_local = any(raw_import.startswith(prefix) for prefix in ["components/", "utils/", "hooks/", "assets/"])
                
                if not is_local:
                    base_pkg = raw_import.split('/')[0]
                    # Handle @scoped/pkg correctly
                    if raw_import.startswith("@"):
                        base_pkg = "/".join(raw_import.split('/')[:2])

                    if raw_import not in allowed_externals and base_pkg not in allowed_externals:
                        err_msg = f"[Dependency Tracker] Unsupported library '{raw_import}'. Grounding: Only React, Lucide, and Framer-Motion are allowed."
                        logger.warning(err_msg)
                        errors.append(err_msg)
                    continue
                else:
                    target_base = f"src/{raw_import}"
            else:
                # Local File Check (relative to current file)
                target_base = _resolve_import_path(file_path, raw_import)
            
            # Valid exact match?
            if target_base in current_code:
                continue
                
            # Valid match with implied extensions?
            if raw_import.endswith(".css"):
                if "index.css" in target_base:
                    continue
            
            found = False
            for ext in [".jsx", ".js", ".ts", ".tsx", "/index.jsx", "/index.js"]:
                if (target_base + ext) in current_code:
                    found = True
                    break
            
            # Global index.css special exception
            if "index.css" in target_base:
                found = True
                
            if not found:
                err_msg = f"[Dependency Tracker] File '{file_path}' imports '{raw_import}', but that file does not exist in the generated code."
                logger.warning(err_msg)
                errors.append(err_msg)

    if errors:
        logger.error(f"[Dependency Tracker] Intercepted {len(errors)} broken imports. Failing fast.")

    return {"dependency_errors": errors}
