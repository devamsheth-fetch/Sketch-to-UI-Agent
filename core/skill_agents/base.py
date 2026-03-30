"""
brain/skills/base.py
-------------------
Shared utilities and constants for all skills.
"""

from __future__ import annotations
import os
import logging
from pathlib import Path
from langchain_google_genai import ChatGoogleGenerativeAI
from core.state import AgentState
from hosting.provider import SHOWROOM_DIR

logger = logging.getLogger(__name__)

# --- Tool Versions (Grounding) ---
from core.skill_agents.glossary import (
    REACT_VERSION, LUCIDE_VERSION, TAILWIND_VERSION, FRAMER_MOTION_VERSION
)

# --- Premium Design System Tokens ---
DESIGN_SYSTEM_PROMPT = """
PREMIUM DESIGN SYSTEM & AESTHETICS (MANDATORY):
- ENFORCE "PREMIUM" VISUALS: Use subtle gradients (e.g., 'bg-gradient-to-br from-slate-50 to-white'), distinct shadows (shadow-xl), and glassmorphism (backdrop-blur-md) to create depth.
- CONTRAST & READABILITY: Primary text must achieve WCAG high-contrast. Never use light grey on white. Headers must be bold and distinct.
- INTERACTIVE ELEMENTS: Buttons and inputs MUST have a clear visual border or background shift. Use hover effects (e.g., 'hover:scale-[1.02] shadow-2xl') to make the UI feel alive.
- SPACING & RADII: Use a consistent 4px scale. Prefer generous padding (p-6, p-8) and large corner radii (rounded-3xl, rounded-2xl) for a modern, 'app-like' feel.
- ICONS: Use Lucide-react icons consistently for all navigation, search, and action items.
""".strip()

def _get_project_dir(state: AgentState) -> Path:
    """Return the absolute path to the specific project directory."""
    project_dir = SHOWROOM_DIR / state["user_id"] / state["project_name"]
    project_dir.mkdir(parents=True, exist_ok=True)
    return project_dir

def _build_llm(system_instruction: str | None = None, model: str = "gemini-3.1-flash-lite-preview") -> ChatGoogleGenerativeAI:
    """Build a Gemini 3.1 Flash-Lite model with anchored system instructions for caching."""
    # Use model_kwargs to pass system_instruction to avoid ChatGoogleGenerativeAI version warnings
    # while still ensuring it's treated as a top-level system instruction by the Gemini API.
    model_kwargs = {}
    if system_instruction:
        model_kwargs["system_instruction"] = system_instruction

    return ChatGoogleGenerativeAI(
        model=model,
        google_api_key=os.getenv("GOOGLE_API_KEY"),
        temperature=0.1,
        max_retries=10,  # Increased for stability during high demand
        timeout=120,    # 2 minute timeout for complex generation
        model_kwargs=model_kwargs
    )

def _b64_to_image_part(b64_str: str, mime: str = "image/png") -> dict:
    """Return a LangChain inline-data image dict from a base64 string."""
    return {
        "type": "image_url",
        "image_url": {"url": f"data:{mime};base64,{b64_str}"},
    }

def _url_to_image_part(url: str) -> dict:
    """Return a LangChain image_url dict from a remote URL."""
    return {
        "type": "image_url",
        "image_url": {"url": url},
    }
