"""
main.py
-------
The central entry point for the Iterative Whiteboard-to-Code Validator.
Orchestrates the Brain (agent logic), the Showroom (UI display), 
and the Bridge (ASI1 connectivity).
"""

from __future__ import annotations

import logging
import os
import atexit
from dotenv import load_dotenv

# Load configuration before anything else
load_dotenv()

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("main")

# Playwright workaround for asyncio loops
# try:
#     import nest_asyncio
#     nest_asyncio.apply()
# except ImportError:
#     pass

from communication.asi1_uagent import agent
from hosting.provider import stop_showroom_provider


import signal
import sys

def main():
    """
    Bootstrap and run the modular agent.
    """
    logger.info("🎨 Starting Whiteboard-to-Code Validator (Orchestrated)...")
    logger.info(f"🌐 ASI1 Bridge ready at port {os.getenv('AGENT_PORT', '8000')}.")
    logger.info("🚀 Launching agent message loop (Ctrl+C to stop)...")
    
    try:
        agent.run()
    except Exception as e:
        import traceback
        logger.error(f"❌ Critical runtime error in agent loop:\n{traceback.format_exc()}")

if __name__ == "__main__":
    main()
