"""
core/skill_agents/glossary.py
---------------------------
Source of Truth for tool versions and allowed library components.
"""

# TOOL VERSIONS (Fixed for Grounding)
REACT_VERSION = "18.2.0"
LUCIDE_VERSION = "0.463.0"
TAILWIND_VERSION = "3.4.1"
FRAMER_MOTION_VERSION = "11.0.0"

# ALLOWED ICON SAMPLES (Commonly used by 27B)
ALLOWED_ICONS = [
    "MessageSquare", "Send", "User", "Bell", "Layout", "Settings", 
    "LogOut", "Search", "ChevronRight", "ChevronDown", "Plus", "Minus",
    "Check", "X", "Info", "AlertCircle", "Clock", "Calendar", "Home",
    "List", "Grid", "Layers", "Cpu", "Activity", "Database", "Shield"
]

# ALLOWED TAILWIND TOKENS
VALID_RADII = ["rounded-sm", "rounded", "rounded-md", "rounded-lg", "rounded-xl", "rounded-2xl", "rounded-full"]
VALID_SHADOWS = ["shadow-sm", "shadow", "shadow-md", "shadow-lg", "shadow-xl", "shadow-2xl", "shadow-inner"]
