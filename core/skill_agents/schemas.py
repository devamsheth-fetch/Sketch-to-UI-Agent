"""
core/skill_agents/schemas.py
---------------------------
Pydantic models for simplified, functional-first UI generation.
"""

from typing import List, Optional, Literal
from pydantic import BaseModel, Field

# --- Simplified Architect Schema (Replaces over-engineered AST) ---

class UIEdge(BaseModel):
    source_id: str = Field(..., description="Node ID sending the signal")
    target_id: str = Field(..., description="Node ID affected by the signal")
    signal: str = Field(..., description="Trigger: click, hover, change")
    effect: str = Field(..., description="Action: toggle, filter, update")

class ComponentSpec(BaseModel):
    """A flat functional definition of a UI element."""
    node_id: str = Field(..., description="Unique ID (e.g. 'help-me-btn')")
    role: str = Field(..., description="sidebar | dropdown | tabs | chat-interface | help-me | selection-grid | button | nav-link")
    label: str = Field(default="", description="The LITERAL text label from the user's prompt (e.g. 'Chat')")
    options: List[str] = Field(default_factory=list, description="Literal list of options (e.g. ['Item 1', 'Item 2'])")
    default_selection: str = Field(default="", description="The item to be selected by default")
    logic: str = Field(..., description="Functional behavior: 'On click, toggle the help-me dropdown visibility'")

class UIBlueprint(BaseModel):
    """The development plan (Plan Mode) for the Coder."""
    layout_plan: str = Field(..., description="Markdown description of the 3-column layout and general theme (Midnight/Light/Gradients)")
    functional_specs: List[ComponentSpec] = Field(..., description="Flat list of functional components to build (Sidebars, Buttons, Dropdowns)")
    view_logic: dict = Field(..., description="Global state definitions (e.g. {'isHelpOpen': false, 'activeTab': 'tab1'})")
    connectivity_graph: List[UIEdge] = Field(default_factory=list, description="Event and data flow mapping")
    planned_structure: List[str] = Field(..., description="List of required src/ files (App.jsx, Sidebar.jsx, etc.)")

# --- Coder Plan Schema ---
class BuildFile(BaseModel):
    file: str = Field(..., description="Relative path (e.g. 'src/components/Sidebar.jsx')")
    priority: int = Field(..., description="1-10 (1 is highest, e.g. index.css/App.jsx)")
    role: str = Field(..., description="What this file does functionally")
    state: List[str] = Field(default_factory=list)
    imports: List[str] = Field(default_factory=list)

class BuildPlan(BaseModel):
    plan: List[BuildFile]

# --- Critic Schema ---
class QAResult(BaseModel):
    passed: bool = Field(..., description="True if UI is 95% faithful and functionally correct")
    next_step: Literal["coder", "designer"] = Field(..., description="Where to route for fixes")
    critique: str = Field(..., description="Actionable fixes and exact error quotes")
