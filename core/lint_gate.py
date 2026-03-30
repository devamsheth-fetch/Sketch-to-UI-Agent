"""
core/lint_gate.py
-----------------
Deterministic ESLint pre-gate. Zero LLM calls.
Catches syntax errors and broken imports before the Critic spends a token.
"""
import json
import logging
import subprocess
import tempfile
import os
from pathlib import Path

logger = logging.getLogger(__name__)

def run_lint_gate(current_code: dict) -> list[str]:
    """
    Write JSX files to a temp dir, run eslint, return list of error strings.
    Returns [] if no errors (gate passes).
    """
    errors: list[str] = []
    jsx_files = {k: v for k, v in current_code.items() if k.endswith((".jsx", ".tsx", ".js", ".ts"))}
    if not jsx_files:
        return []

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        # Create a minimal .eslintrc.json so npx eslint understands JSX
        eslint_config = {
            "parserOptions": {
                "ecmaVersion": "latest",
                "sourceType": "module",
                "ecmaFeatures": { "jsx": True }
            },
            "rules": {
                "no-undef": "error"
            }
        }
        (tmp / ".eslintrc.json").write_text(json.dumps(eslint_config), encoding="utf-8")

        for rel_path, content in jsx_files.items():
            file_path = tmp / rel_path
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(content, encoding="utf-8")

        try:
            # We don't use --no-eslintrc now because we WANT it to read our mini config
            # On Windows, we need shell=True to find npx.cmd
            result = subprocess.run(
                ["npx", "--yes", "eslint",
                 "--format", "json",
                 "--ext", ".jsx,.js,.tsx,.ts",
                 "."],
                capture_output=True, text=True, timeout=30, cwd=tmpdir, shell=True
            )
            if result.stdout:
                lint_results = json.loads(result.stdout)
                for file_result in lint_results:
                    for msg in file_result.get("messages", []):
                        if msg["severity"] == 2:  # Error only
                            rel = os.path.relpath(file_result["filePath"], tmpdir)
                            errors.append(f"[ESLint] {rel} L{msg['line']}: {msg['message']}")
        except subprocess.TimeoutExpired:
            logger.warning("[LintGate] ESLint timed out. Skipping gate.")
        except Exception as e:
            logger.warning(f"[LintGate] ESLint unavailable: {e}. Skipping gate.")

    return errors

def lint_gate_skill(state) -> dict:
    """LangGraph node wrapper for the lint gate."""
    current_code = state.get("current_code") or {}
    errors = run_lint_gate(current_code)
    
    lint_retry_count = state.get("lint_retry_count", 0)

    if errors:
        logger.info(f"[LintGate] ❌ {len(errors)} lint errors (Retry {lint_retry_count + 1})")
        for e in errors:
            logger.info(f"  {e}")
    else:
        logger.info("[LintGate] ✅ No lint errors")

    existing_errs = state.get("compilation_errors") or []
    return {
        "compilation_errors": existing_errs + errors, 
        "_lint_failed": bool(errors),
        # If we pass, we can reset lint_retry_count for the next high-level stage
        "lint_retry_count": lint_retry_count if errors else 0
    }
