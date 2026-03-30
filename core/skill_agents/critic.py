import asyncio
import base64
import json
import logging
import os
import re
from langchain_core.messages import HumanMessage
from core.skill_agents.base import (
    _build_llm, _b64_to_image_part, _url_to_image_part, _get_project_dir,
    DESIGN_SYSTEM_PROMPT
)
from core.state import AgentState
from core.utils import _ensure_vite_project, scaffold_structure

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Renderer Tool (Dual Viewport)
# ---------------------------------------------------------------------------

async def _take_screenshots(url: str, requested_viewports: list[str]) -> tuple[dict[str, str], list[str]]:
    """Headless Playwright render for specified viewports. Returns ({viewport_name: b64}, errors)."""
    from playwright.async_api import async_playwright
    errors: list[str] = []
    screenshots: dict[str, str] = {}

    viewports_config = {
        "desktop": {"width": 1280, "height": 800},
        "mobile": {"width": 390, "height": 844}  # iPhone 14
    }

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        context = await browser.new_context()
        page = await context.new_page()

        page.on("console", lambda msg: errors.append(f"[Console {msg.type}] {msg.text}") if msg.type in ["error", "warning"] else None)
        page.on("pageerror", lambda exc: errors.append(f"[PageError] {exc.message}"))

        max_retries = 5
        for i in range(max_retries):
            try:
                if i > 0:
                    await asyncio.sleep(1 * i)
                await page.goto(url, wait_until="networkidle", timeout=10000)

                # Check for Vite errors
                try:
                    overlay_exists = await page.evaluate("!!document.querySelector('vite-error-overlay')")
                    if overlay_exists:
                        overlay_text = await page.evaluate("document.querySelector('vite-error-overlay').shadowRoot.textContent")
                        errors.append(f"[ViteOverlay] {overlay_text.strip()}")
                except:
                    pass

                # Take screenshots for requested viewports
                for name in requested_viewports:
                    if name not in viewports_config:
                        continue
                    dimensions = viewports_config[name]
                    await page.set_viewport_size(dimensions)
                    await page.wait_for_timeout(100)
                    shot_bytes = await page.screenshot(full_page=False)
                    screenshots[name] = base64.b64encode(shot_bytes).decode("utf-8")

                break
            except Exception as e:
                if i < max_retries - 1:
                    continue
                else:
                    await browser.close()
                    raise e

        await browser.close()

    return screenshots, list(set(errors))


async def _render(state: AgentState, requested_viewports: list[str]) -> tuple[dict[str, str], list[str]]:
    project_dir = _get_project_dir(state)
    _ensure_vite_project(project_dir)

    if state.get("planned_structure"):
        scaffold_structure(project_dir, state["planned_structure"])

    current_code = state.get("current_code") or {}
    for rel_path, content in current_code.items():
        file_path = project_dir / rel_path
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")

    port = os.getenv("PREVIEW_PORT", "8080")
    url = f"http://localhost:{port}/"
    return await _take_screenshots(url, requested_viewports)


# ---------------------------------------------------------------------------
# Critic Agent — LLM Evaluation
# ---------------------------------------------------------------------------

CRITIC_SYSTEM = f"""
You are a Lead QA Engineer. Evaluate the UI on: 1) Code correctness, 2) Visual fidelity vs wireframe{{mobile_clause}}, 3) Accessibility & Readability.

{DESIGN_SYSTEM_PROMPT}

MANDATORY AUDIT RULES:
1. READABILITY & CONTRAST: If text is hard to read against the background (#0D0D0D), FAIL immediately.
2. STRUCTURAL FIDELITY: Every interactive element identified in the Architect's Functional Specs MUST be visually present. 
3. RAG & FALLBACK AUDIT: 
   - For standard roles (Sidebar, Tabs, Dropdowns), verify the Coder used the Hardened Reference Patterns.
   - For UNIQUE/CUSTOM components NOT in the RAG library, ALLOW scratch-built elements IF they match the 'Premium' dark-mode aesthetic and are functional.
4. CONNECTIVITY: Match Coder's handlers against the `connectivity_graph`.

SCORING:
- There is NO '95% Pass' leniency. If contrast is poor or components are missing, passed=false.
- ROUTING (CRITICAL): 
    - "designer" = WRONG LAYOUT. e.g. Missing a second sidebar, wrong number of columns, missing major regions.
    - "coder" = WRONG STYLING. e.g. Color mismatch, button positioning, contrast issues, or minor logic errors.

Respond with JSON:
{{{{
  "passed": true | false,
  "next_step": "coder" | "designer",
  "critique": "<Detail every failure: list missing nodes, specific contrast violations, and fix instructions>"
}}}}
""".strip()

from core.skill_agents.schemas import QAResult

# ---------------------------------------------------------------------------
# Deterministic Pre-Scan (Zero API cost — runs before LLM critic)
# ---------------------------------------------------------------------------

# Maps user description keywords → code patterns that MUST be present
COMPONENT_SIGNALS: list[tuple[list[str], list[str], str]] = [
    # (keywords_in_user_text, code_patterns_to_check (ANY), failure_message)
    (["dropdown", "drop-down", "popover", "picker"], ["isOpen", "show", "active"], "Dropdown/Popover requires a state variable (e.g., isOpen) — none found."),
    (["tabs", "tab"], ["activeTab", "selectedTab", "currentTab", "active"], "Tabs require an 'activeTab' or similar state variable — none found in code."),
]


def _deterministic_scan(user_feedback: list[str], current_code: dict) -> tuple[bool, str]:
    """
    Scan generated code for required component patterns based on user description.
    Returns (passed: bool, critique: str).
    """
    if not user_feedback or not current_code:
        return True, ""

    feedback_lower = " ".join(user_feedback).lower()
    all_code = "\n".join(current_code.values())
    failures = []

    for keywords, patterns, message in COMPONENT_SIGNALS:
        if any(kw in feedback_lower for kw in keywords):
            if not any(pat in all_code for pat in patterns):
                failures.append(f"[DeterministicScan] {message}")

    if failures:
        return False, "\n".join(failures)
    return True, ""


async def critic_skill(state: AgentState) -> dict[str, any]:
    """Deterministic pre-scan + LLM visual/code quality evaluation."""
    iteration = state.get("iteration_count", 0)
    max_iter = int(os.getenv("MAX_ITERATIONS", "5"))
    soft_max = max(1, max_iter // 2)

    user_feedback = state.get("user_feedback") or []
    current_code = state.get("current_code") or {}

    # ── Deterministic Pre-Scan (zero API cost) ────────────────────────────────
    scan_passed, scan_critique = _deterministic_scan(user_feedback, current_code)
    if not scan_passed:
        logger.info(f"[Critic] ❌ DETERMINISTIC FAIL (Route: CODER) — Iteration {iteration + 1}")
        logger.info(f"⚠️ [DeterministicScan]:\n{scan_critique}")
        return {
            "compilation_errors": [],
            "critique_feedback": scan_critique,
            "next_step": "coder",
            "__passed__": False,
            "current_screenshot": state.get("current_screenshot", ""),
        }

    # ── LLM Visual Evaluation ─────────────────────────────────────────────────
    feedback_str = " ".join(user_feedback).lower()
    mobile_keywords = ["mobile", "phone", "responsive", "small screen", "handheld", "portrait"]
    include_mobile = any(kw in feedback_str for kw in mobile_keywords)

    requested_viewports = ["desktop"]
    if include_mobile:
        requested_viewports.append("mobile")

    logger.info(f"[Critic] ▶ Evaluation {iteration + 1}")
    screenshots, errors = await _render(state, requested_viewports)

    mobile_clause = ", 3) Mobile responsiveness" if include_mobile else ""
    anchored_system = CRITIC_SYSTEM.format(mobile_clause=mobile_clause)
    if (iteration + 1) >= soft_max:
        anchored_system += (
            "\n\nLAST CHANCE MODE: This is near the final iteration. "
            "Be lenient on minor styling, but STILL FAIL if: (1) a component explicitly "
            "requested in the user description is absent, (2) tabs or dropdowns are missing "
            "where the user asked for them, or (3) contrast is critically poor."
        )

    llm = _build_llm(system_instruction=anchored_system).with_structured_output(QAResult)
    content_parts: list = []

    # Attach wireframe sketch
    image_url = state.get("image_url")
    image_b64 = state.get("original_image")
    if image_url:
        content_parts.append(HumanMessage(content=[_url_to_image_part(image_url)]))
    elif image_b64:
        content_parts.append(HumanMessage(content=[_b64_to_image_part(image_b64)]))

    # Attach dynamic context (Environment + Description)
    from core.skill_agents.glossary import (
        REACT_VERSION, LUCIDE_VERSION, TAILWIND_VERSION, FRAMER_MOTION_VERSION
    )
    
    env_text = (
        f"### Build Environment Context:\n"
        f"- React: {REACT_VERSION}\n"
        f"- Lucide: {LUCIDE_VERSION}\n"
        f"- Tailwind: {TAILWIND_VERSION}\n"
        f"- Framer-Motion: {FRAMER_MOTION_VERSION}\n\n"
    )

    feedback_text = "\n".join(f"- {f}" for f in user_feedback)
    content_parts.append(HumanMessage(content=(
        f"{env_text}### User's Original Description (MUST BE SATISFIED):\n{feedback_text}\n"
        "Use this as your primary checklist for evaluation."
    )))

    if screenshots.get("desktop"):
        content_parts.append(HumanMessage(content=["### Current Desktop:\n", _b64_to_image_part(screenshots["desktop"])]))
    if screenshots.get("mobile"):
        content_parts.append(HumanMessage(content=["### Current Mobile:\n", _b64_to_image_part(screenshots["mobile"])]))

    detail_text = f"### ERRORS:\n{chr(10).join(errors) if errors else 'None'}\n\n"
    code_blocks = [f"--- FILE: {p} ---\n{c}" for p, c in current_code.items()]
    detail_text += "### CODE:\n" + "\n\n".join(code_blocks)
    content_parts.append(HumanMessage(content=detail_text))

    try:
        res: QAResult = await llm.ainvoke(content_parts)
        passed = res.passed
        next_step = res.next_step
        critique_text = res.critique

        # Routing override: structural issues → designer
        if not passed and next_step == "coder":
            # Only override to designer for MAJOR MISSING REGIONS or WRONG COLUMNS
            structural_keywords = ["missing column", "wrong layout", "missing sidebar", "structure is incorrect"]
            if any(kw in critique_text.lower() for kw in structural_keywords):
                next_step = "designer"

        verdict = "✅ PASSED" if passed else f"❌ FAILED (Route: {next_step.upper()})"
        logger.info(f"[Critic] {verdict} — Iteration {iteration + 1}")
        if not passed:
            logger.info(f"⚠️ [Critic Critique]:\n{critique_text}")

        # --- DEBUG HOOK: Write critique to file for user inspection ---
        try:
            project_dir = _get_project_dir(state)
            debug_path = project_dir / "src" / "critic_feedback.txt"
            debug_path.parent.mkdir(parents=True, exist_ok=True)
            with open(debug_path, "w", encoding="utf-8") as f:
                f.write(f"QA VERDICT ({iteration + 1}): {'PASSED' if passed else 'FAILED'}\n")
                f.write(f"NEXT ROUTE: {next_step.upper()}\n")
                f.write("-" * 30 + "\n")
                f.write(critique_text)
            logger.info(f"[Critic] 📝 Critique written to {debug_path}")
        except Exception as deb_err:
            logger.warning(f"[Critic] ⚠️ Could not write debug feedback: {deb_err}")

        return {
            "compilation_errors": errors,
            "critique_feedback": critique_text,
            "next_step": next_step,
            "__passed__": passed,
            "current_screenshot": screenshots.get("desktop"),
        }
    except Exception as e:
        logger.error(f"[Critic] Schema-based evaluation failed: {e}")
        return {"__passed__": False, "next_step": "coder", "critique_feedback": str(e)}
