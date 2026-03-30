"""
hosting/provider.py
------------------
The "delivery" host that provides access to the generated UI (outside project root).
Serves the web content on PREVIEW_PORT (default 8080) in a daemon thread.
"""

from __future__ import annotations

import os
import subprocess
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

# Move showroom ONE LEVEL UP to avoid IDE/repo locks (e.g. VS Code watching the repo)
SHOWROOM_DIR = Path(__file__).parent.parent.parent / "mock-ui-showroom"
SHOWROOM_DIR.mkdir(exist_ok=True)

PREVIEW_PORT = os.getenv("PREVIEW_PORT", "8080")

_vite_process = None
_current_project_path = None

def _kill_process_on_port(port: str | int) -> None:
    """Find and kill any process listening on the specified port, plus orphaned showroom processes (Windows)."""
    if os.name == "nt":
        try:
            # 1. Kill by port
            output = subprocess.check_output("netstat -ano", shell=True).decode()
            for line in output.splitlines():
                parts = line.split()
                if len(parts) >= 5 and parts[3] == "LISTENING":
                    local_addr = parts[1]
                    if local_addr.endswith(f":{port}"):
                        pid = parts[4]
                        logger.info(f"[Gateway] Found process {pid} on port {port}. Killing...")
                        subprocess.run(["taskkill", "/F", "/T", "/PID", pid], 
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            
            # 2. Aggressive orphaned Vite cleanup using wmic (kills any node running from showroom)
            subprocess.run(
                'wmic process where "name=\'node.exe\' and commandline like \'%mock-ui-showroom%\'" call terminate',
                shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
        except Exception as e:
            logger.error(f"[Gateway] Failed to kill process on port {port}: {e}")

def stop_showroom_provider() -> None:
    """Safely terminate the Vite server and its child processes."""
    global _vite_process, _current_project_path
    if _vite_process is not None:
        try:
            if os.name == "nt":
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(_vite_process.pid)], 
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                _vite_process.terminate()
        except Exception:
            pass
        finally:
            _vite_process = None
            _current_project_path = None
    
    # Always try to clear the port just in case
    _kill_process_on_port(PREVIEW_PORT)

def start_showroom_provider(project_path: Path | None = None) -> None:
    """
    Launch the showroom via Vite's dev server in a background process.
    Only restarts if the project_path has changed.
    """
    global _vite_process, _current_project_path
    
    target_dir = project_path if project_path else SHOWROOM_DIR

    # 1. OPTIMIZATION: If already running for THIS project, don't restart.
    if _vite_process is not None and _vite_process.poll() is None:
        if str(_current_project_path) == str(target_dir):
            logger.info(f"🌐 [Hosting] Vite is already alive for {target_dir}. Skipping restart.")
            return

    # 2. Hard reset: Ensure the port is free to release file locks from orphaned processes
    stop_showroom_provider()

    logger.info(f"🌐 [Hosting] Starting Vite Dev Server on port {PREVIEW_PORT} in {target_dir}...")
    
    try:
        _current_project_path = target_dir
        # We run it detached (or just in background) to avoid blocking
        _vite_process = subprocess.Popen(
            ["npm", "run", "dev", "--", "--port", PREVIEW_PORT],
            cwd=str(target_dir),
            shell=True,  # Useful on Windows to resolve npm.cmd
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        logger.info("[Gateway] Vite Dev Server started successfully.")
    except Exception as exc:
        logger.error(f"[Gateway] Failed to start Vite server: {exc}")
        _current_project_path = None
