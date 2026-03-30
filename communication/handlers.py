"""
bridge/handlers.py
------------------
Modular chat handlers for the ASI1 uAgent Bridge.
"""

from __future__ import annotations
import logging
import os
import re as regex
import shutil
import time
import difflib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, cast

from uagents import Context
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    EndSessionContent,
    ResourceContent,
    StartSessionContent,
    TextContent,
)

from core.workflow import LLMWorkflow
from core.utils import _ensure_vite_project
from hosting.provider import start_showroom_provider, stop_showroom_provider, SHOWROOM_DIR, PREVIEW_PORT
from communication.export import create_and_upload_zip
from uagents_core.contrib.protocols.payment import RequestPayment, Funds, RejectPayment
import stripe

logger = logging.getLogger(__name__)

async def process_chat_message(
    ctx: Context, 
    sender: str, 
    msg: ChatMessage, 
    agent: Any
):
    """Refined, single-pass chat processor with no duplicates."""
    if not sender: return

    # 1. Content Extraction (Mediscan Robust Pattern)
    text_content = ""
    image_url = None
    for item in msg.content:
        # Start/End Session handlers
        if hasattr(item, "type"):
            if item.type == "start_session":
                await ctx.send(sender, ChatMessage(content=[TextContent(text="🎨 **Welcome!** Please upload a **sketch** to start your UI project. 🚀")]))
                return
            if item.type == "end_session":
                agent._pending_conflicts.pop(sender, None)
                agent._active_projects.pop(sender, None)
                return
        # Text/Image Extraction
        if hasattr(item, "text") and item.text:
            text_content += (item.text or "") + " "
        if hasattr(item, "resource") and hasattr(item.resource, "uri"):
            image_url = item.resource.uri
        elif hasattr(item, "url") and item.url: 
            image_url = item.url

    text = text_content.strip()
    if not image_url:
        import re
        md_match = re.search(r'!\[.*?\]\((https?://.*?\.(?:jpg|jpeg|png|webp).*?)\)', text, re.IGNORECASE)
        if md_match: image_url = md_match.group(1)
        else:
            raw_match = re.search(r'(https?://[^\s\)]+\.(?:jpg|jpeg|png|webp))', text, re.IGNORECASE)
            if raw_match: image_url = raw_match.group(1)

    # 2. Cleanup & Analysis Extraction
    analysis_text = ""
    if image_url and "\n\n" in text:
        parts = text.split("\n\n")
        analysis_text = parts.pop()
        text = "\n\n".join(parts).strip()

    logger.info(f"[ASI1:Inbound] Prompt: {text[:50]}... | Image: {bool(image_url)}")
    clean_prompt = text.replace("@mock-ui-agent", "").strip()
    cmd_text = clean_prompt.lower()

    if "please upload a sketch" in cmd_text or "ready to restart" in cmd_text:
        return

    # 3. Interceptors
    if sender in agent._pending_conflicts:
        await _handle_pending_conflict(ctx, sender, clean_prompt, image_url, analysis_text, agent)
        return
    if cmd_text.startswith("delete project"):
        await _handle_delete_command(ctx, sender, cmd_text)
        return
    if cmd_text.startswith("restart") or cmd_text.startswith("re-start"):
        await _handle_restart_command(ctx, sender, cmd_text, image_url, agent)
        return

    # 4. Identity Determination (Keyword & Sticky Session Based)
    active_name = agent._active_projects.get(sender)
    cached_name = agent._session_project_cache.get(sender)
    pending_info = agent._pending_after_payment.get(sender, {})
    pending_name = pending_info.get("project_name")
    
    # Priority: Active > Cached > Pending
    project_slug = active_name or cached_name or pending_name
    
    user_showroom = SHOWROOM_DIR / sender
    is_initiation = any(kw in cmd_text for kw in ["build", "create", "make"])
    is_unbound = (active_name is None)
    
    # Check for direct keyword matches in the current prompt (highest priority override)
    if user_showroom.exists():
        existing_dirs = [d.name for d in user_showroom.iterdir() if d.is_dir()]
        for d_name in existing_dirs:
            clean_d = d_name.replace("-", " ").lower()
            if clean_d in cmd_text:
                project_slug = d_name
                break
    
    # If starting a NEW build, only use naming LLM if we are UNNAMED or currently 'untitled'
    if is_initiation:
        # Never override a specific name (like 'asi1-dashboard') once it's set
        if not project_slug or project_slug == "untitled-project":
            project_slug = await _extract_project_name_llm(cmd_text, agent)
    
    # Finalize slug
    if not project_slug:
        project_slug = "untitled-project"
        
    # STICKY PERSISTENCE: Save it immediately for the lifetime of this "turn"
    if project_slug != "untitled-project":
        agent._active_projects[sender] = project_slug
        agent._session_project_cache[sender] = project_slug
    
    logger.info(f"🏷️ [ASI1] Project Identification: slug='{project_slug}' | active='{active_name}' | cached='{cached_name}'")
        
    project_path = SHOWROOM_DIR / sender / project_slug
    is_new_project = not project_path.exists()
    
    # 5. Export Gate ($2)
    if any(k in cmd_text for k in ["download", "export", "zip", "save code"]) and active_name:
        is_paid = agent._paid_actions.pop(sender, None) == "download_project"
        if not is_paid:
            try:
                return_url = f"https://agentverse.ai/payment-success?session_id={{CHECKOUT_SESSION_ID}}&chat_session_id={ctx.session}&user={sender}"
                checkout_session = stripe.checkout.Session.create(
                    ui_mode='embedded', 
                    redirect_on_completion="if_required", 
                    payment_method_types=['card'],
                    expires_at=int(time.time()) + 3600,
                    line_items=[{
                        'price_data': {
                            'currency': 'usd', 
                            'product_data': {'name': f'MockUI Source Export: {active_name}'}, 
                            'unit_amount': 200 
                        }, 
                        'quantity': 1 
                    }],
                    mode='payment', 
                    return_url=return_url,
                    metadata={ 
                        "user_address": sender, 
                        "session_id": str(ctx.session), 
                        "service": "mock-ui-generation", 
                        "action": "download_project" 
                    },
                )
                agent._pending_after_payment[sender] = {"msg": msg}
                await ctx.send(sender, RequestPayment(
                    accepted_funds=[Funds(currency="USD", amount="2.00", payment_method="stripe")],
                    recipient=str(agent._agent.address), 
                    reference=str(ctx.session), 
                    description=f"Export Source Code: {active_name}",
                    deadline_seconds=86400, # 24 hours
                    metadata={ 
                        "stripe": { 
                            "client_secret": checkout_session.client_secret, 
                            "id": checkout_session.id, 
                            "checkout_session_id": checkout_session.id, 
                            "publishable_key": (os.getenv("STRIPE_PUBLISHABLE_KEY") or "").strip(), 
                            "amount_cents": 200, 
                            "ui_mode": "embedded" 
                        }, 
                        "service": "mock-ui-generation", 
                        "action": "generation" 
                    }
                ))
                return
            except Exception as e:
                logger.error(f"❌ Stripe download session failed: {e}")
                return
        else:
            download_url = create_and_upload_zip(str(project_path), f"{active_name}_export")
            msg_text = f"📦 **Export Ready!** Use the link below to download your source code:\n\n{download_url}" if download_url else "❌ Export failed."
            await ctx.send(sender, ChatMessage(content=[TextContent(text=msg_text)]))
            return

    # 6. New Project Gate ($5)
    if is_new_project:
        if not image_url:
            # Special Guest Experience / Onboarding
            if is_unbound:
                user_showroom = SHOWROOM_DIR / sender
                if user_showroom.exists():
                    all_dirs = [d.name for d in user_showroom.iterdir() if d.is_dir()]
                    # Only list projects similar to the current prompt
                    similar_dirs = []
                    for d in all_dirs:
                        clean_d = d.replace("-", " ").lower()
                        # Strictly share keywords > 3 chars
                        if any(word in cmd_text for word in clean_d.split() if len(word) > 3):
                            similar_dirs.append(d)
                    
                    if similar_dirs:
                        options = ", ".join([f"**{d}**" for d in sorted(similar_dirs, reverse=True)[:3]])
                        msg_text = f"👋 **Welcome!** I matching projects: {options}\n\nTo continue, say 'continue [name]'. Otherwise, please upload a **sketch**!"
                        await ctx.send(sender, ChatMessage(content=[TextContent(type="text", text=msg_text)]))
                        return

            # Default initiation prompt (Personalized Welcome)
            await ctx.send(sender, ChatMessage(content=[TextContent(type="text", text="👋 **Welcome! Let's build something amazing.**\n\nPlease upload a **sketch/wireframe** image to start your project (Initial build fee: $5.00).")]))
            return
        
        try:
            return_url = f"https://agentverse.ai/payment-success?session_id={{CHECKOUT_SESSION_ID}}&chat_session_id={ctx.session}&user={sender}"
            checkout_session = stripe.checkout.Session.create(
                ui_mode='embedded', 
                redirect_on_completion="if_required", 
                payment_method_types=['card'],
                line_items=[{
                    'price_data': {
                        'currency': 'usd', 
                        'product_data': {'name': f'MockUI UI Session: {project_slug}'}, 
                        'unit_amount': 500 
                    }, 
                    'quantity': 1 
                }],
                mode='payment', 
                return_url=return_url,
                metadata={ 
                    "user_address": sender, 
                    "session_id": str(ctx.session), 
                    "service": "mock-ui-generation", 
                    "action": "initiate_project" 
                },
            )
            # Create folder immediately
            project_path.mkdir(parents=True, exist_ok=True)
            logger.info(f"📁 Pre-created project directory: {project_path}")
            
            agent._pending_after_payment[sender] = {"msg": msg, "project_name": project_slug}
            await ctx.send(sender, RequestPayment(
                accepted_funds=[Funds(currency="USD", amount="5.00", payment_method="stripe")],
                recipient=str(agent._agent.address),
                reference=str(ctx.session), 
                description=f"Initiate MockUI Session: {project_slug}",
                deadline_seconds=600, # 10 minutes
                metadata={ 
                    "stripe": { 
                        "client_secret": checkout_session.client_secret, 
                        "id": checkout_session.id, 
                        "checkout_session_id": checkout_session.id, 
                        "publishable_key": (os.getenv("STRIPE_PUBLISHABLE_KEY") or "").strip(), 
                        "currency": "usd",
                        "amount_cents": 500, 
                        "ui_mode": "embedded" 
                    }, 
                    "service": "mock-ui-generation", 
                    "action": "initiate_project" 
                }
            ))
            logger.info(f"💳 $5 Payment requested for project '{project_slug}' from {sender}")
            return
        except Exception as e:
            logger.error(f"❌ Stripe build session failed: {e}")
            return

    # 7. Conflict Detection (Existing name match for unbound users)
    if project_slug != "untitled-project" and await _detect_and_prompt_conflict(ctx, sender, project_slug, image_url, text, agent):
        return

    # 8. Commit State & Execute Brain
    agent._active_projects[sender] = project_slug
    await _execute_thought(
        ctx, sender, 
        user_id=sender, project_name=project_slug, 
        image_url=image_url, text_feedback=text, 
        analysis_text=analysis_text, agent=agent
    )

async def _handle_pending_conflict(ctx: Context, sender: str, text: str, image_url: str, analysis_text: str, agent: Any):
    pending = agent._pending_conflicts[sender]
    
    # Choice A: Sketch Response
    if pending.get("_awaiting_sketch") and image_url:
        old_name = str(pending.get("_old_name") or pending.get("project_name") or "")
        new_slug = str(pending.get("_new_slug") or pending.get("original_name") or old_name or "")
        
        reset_mem = bool(pending.get("_needs_mem_reset", False))

        agent._pending_conflicts.pop(sender)
        agent._active_projects[sender] = new_slug
        
        # IMPORTANT: Preserve the NEW description/text from the current message!
        fresh_pending = cast(Dict[str, Any], {
            **pending, 
            "image_url": image_url, 
            "project_name": new_slug,
            "text_feedback": text or pending.get("text_feedback"),
            "analysis_text": analysis_text or pending.get("analysis_text", "")
        })
        for key in ["_awaiting_sketch", "_old_name", "_new_slug", "_needs_mem_reset", "_pending_restart"]:
            fresh_pending.pop(key, None)
        
        await _execute_thought(ctx, sender, agent=agent, reset_memory=reset_mem, **fresh_pending)
        return
    
    agent._pending_conflicts.pop(sender)
    choice = text.lower()
    digit_match = regex.search(r"\b([1234])\b", choice)
    digit = digit_match.group(1) if digit_match else None
    
    # Inherit image from pending state if not provided in current message
    img = image_url or pending.get("image_url", "")
    pending["image_url"] = img
    
    is_exact = pending["original_name"] == pending["project_name"]
    
    # Choice Handling Logic...
    if "anyway" in choice or "create" in choice or (digit == "3" and not is_exact):
        agent._active_projects[sender] = pending["original_name"]
        if not img:
            await ctx.send(sender, ChatMessage(content=[TextContent(type="text", text="🎨 **Sketch Required!** Upload an image to start.")]))
            agent._pending_conflicts[sender] = {**pending, "_awaiting_sketch": True, "_new_slug": pending["original_name"]}
            return
        await _execute_thought(ctx, sender, agent=agent, **pending)
        
    elif "continue" in choice or "same" in choice or "keep" in choice or digit == "1":
        agent._active_projects[sender] = pending["project_name"]
        await _execute_thought(ctx, sender, agent=agent, **pending)
        
    elif "restart" in choice or "clean" in choice or "scratch" in choice or digit == "2" or "re-start" in choice:
        old_name = str(pending.get("project_name", ""))
        new_slug = str(pending.get("original_name", old_name))
        
        # Immediate cleanup
        logger.info(f"[MockUIAgent] Exact-Time Reset: Wiping old project '{old_name}'")
        clear_project_dir(sender, old_name)
        
        # Reset memory so next turn starts from scratch
        agent._active_projects.pop(sender, None)
        agent._hosting_started = False

        msg_text = f"🧹 **Project '{old_name}' wiped!** Ready for a fresh start. Please provide your build instructions or a new sketch (Initial build fee: $5.00)."
        await ctx.send(sender, ChatMessage(content=[TextContent(type="text", text=msg_text)]))
        return
        
    elif "rename" in choice or "change" in choice or "different" in choice or digit == "4" or (digit == "3" and is_exact):
        # Physical Rename on disk to preserve 'Paid' status
        old_name = str(pending.get("project_name", ""))
        new_slug = str(pending.get("original_name", old_name))
        old_path = SHOWROOM_DIR / sender / old_name
        new_path = SHOWROOM_DIR / sender / new_slug
        
        if old_path.exists() and not new_path.exists():
            import shutil
            shutil.move(str(old_path), str(new_path))
            logger.info(f"📁 [MockUIAgent] Renamed folder: {old_name} -> {new_slug}")
            await ctx.send(sender, ChatMessage(content=[TextContent(type="text", text=f"✅ Renamed folder to **'{new_slug}'**. Proceeding with revision...")]))
            
            agent._active_projects[sender] = new_slug
            fresh_pending = cast(Dict[str, Any], {**pending, "project_name": new_slug})
            await _execute_thought(ctx, sender, agent=agent, **fresh_pending)
        else:
            await ctx.send(sender, ChatMessage(content=[TextContent(type="text", text="👍 What should we name this new project instead? (Reply with e.g. 'project [New Name]')")]))
        
    else:
        agent._pending_conflicts[sender] = pending
        options = "**[Continue]**, **[Restart]**, or **[Rename]**" if is_exact else f"**[Continue {pending['project_name']}]**, **[Restart {pending['project_name']}]**, **[Create {pending['original_name']}]**, or **[Rename]**"
        await ctx.send(sender, ChatMessage(content=[TextContent(type="text", text=f"🤔 Please choose one of the indicated options: {options}")]))

async def _handle_delete_command(ctx: Context, sender: str, text: str):
    project_to_del = text.lower().replace("delete project", "").strip().strip("'\"")
    project_path = SHOWROOM_DIR / sender / project_to_del
    if project_path.exists():
        shutil.rmtree(project_path)
        await ctx.send(sender, ChatMessage(content=[TextContent(type="text", text=f"🗑️ Project **'{project_to_del}'** deleted.")]))
    else:
        await ctx.send(sender, ChatMessage(content=[TextContent(type="text", text=f"❓ Project '{project_to_del}' not found.")]))

async def _handle_restart_command(ctx: Context, sender: str, text: str, image_url: str, agent: Any):
    cmd_text = text.lower()
    user_showroom = SHOWROOM_DIR / sender
    slug = agent._active_projects.get(sender) # Default to active
    
    # Try to find a specific project name in the restart command
    if user_showroom.exists():
        existing_dirs = [d.name for d in user_showroom.iterdir() if d.is_dir()]
        for d_name in existing_dirs:
            clean_d = d_name.replace("-", " ").lower()
            if clean_d in cmd_text:
                slug = d_name
                break

    if not slug:
        await ctx.send(sender, ChatMessage(content=[TextContent(type="text", text="❓ Which project do you want to restart? (e.g. 'restart asi1-dashboard')")]))
        return

    # Total Reset: Wipe physical and memory state
    logger.info(f"[MockUIAgent] Exact-Time Reset: Wiping old project '{slug}'")
    clear_project_dir(sender, slug)
    
    agent._active_projects.pop(sender, None)
    agent._hosting_started = False

    msg_text = f"🧹 **Project '{slug}' wiped!** Ready for a fresh start. Please provide your build instructions or a new sketch (Initial build fee: $5.00)."
    await ctx.send(sender, ChatMessage(content=[TextContent(type="text", text=msg_text)]))
    return


async def _extract_project_name_llm(prompt: str, agent: Any) -> str:
    """
    Uses a high-speed LLM call to extract a 2-3 word project slug from the user's intent.
    Example: "Build the ASI1 dashboard" -> "asi1-dashboard"
    """
    from core.skill_agents.base import _build_llm
    
    # Strict naming prompt to avoid conversational leakage
    system_msg = (
        "You are a robotic naming utility. Your ONLY task is to extract a 2-3 word project slug from the text. "
        "NO EXPLANATIONS. NO MARKDOWN. NO INTRODUCTIONS. "
        "Example Input: 'Create a premium dashboard for ASI1' -> Example Output: 'asi1-dashboard'"
    )
    
    llm = _build_llm(system_instruction=system_msg)
    try:
        response = await llm.ainvoke(prompt)
        content = response.content
        if isinstance(content, list):
            content = "".join([str(p.get("text", p)) if isinstance(p, dict) else str(p) for p in content])
        
        # Clean and split
        raw_text = str(content).strip().lower()
        
        # Length Safety: If the LLM leaked an essay, take only the first 3-5 words
        words = raw_text.split()
        if len(words) > 6:
            logger.warning(f"⚠️ [Naming] LLM provided too much text. Truncating.")
            raw_text = " ".join(words[:4])
            
        slug = raw_text.replace(" ", "-")
        # Clean up any non-alphanumeric chars besides hyphen
        slug = regex.sub(r"[^a-z0-9-]", "", slug)
        
        # Final safety check: if everything was stripped, fallback
        return slug or "untitled-project"
    except Exception as e:
        logger.warning(f"⚠️ [Naming] LLM naming failed: {e}")
        return "untitled-project"

async def _detect_and_prompt_conflict(ctx: Context, sender: str, project_name: str, image_url: str, text: str, agent: Any) -> bool:
    if project_name == "untitled-project":
        return False # Never conflict on the fallback
    user_showroom = SHOWROOM_DIR / sender
    if user_showroom.exists():
        existing = [d.name for d in user_showroom.iterdir() if d.is_dir()]
        # ONLY prompt if there is an EXACT match
        if project_name in existing:
            # Skip prompt if we are already in an active session for this project
            if project_name == agent._active_projects.get(sender) and agent._hosting_started:
                return False
                
            agent._pending_conflicts[sender] = {
                "user_id": sender, "project_name": project_name, "original_name": project_name,
                "image_url": image_url, "analysis_text": "", "text_feedback": text, "session_id": sender
            }
            response = f"📁 **Project '{project_name}' Already Exists!**\n\n1️⃣ **[Continue]** | 2️⃣ **[Restart]** | 3️⃣ **[Rename]**"
            await ctx.send(sender, ChatMessage(content=[TextContent(type="text", text=response)]))
            return True
    return False

async def _block_invalid_requests(ctx: Context, sender: str, project_name: str, text: str) -> bool:
    is_new = False
    if project_name:
        if not (SHOWROOM_DIR / sender / project_name).exists(): is_new = True
    if is_new or not project_name:
        await ctx.send(sender, ChatMessage(content=[TextContent(type="text", text="🎨 **Welcome!** Please upload a **sketch** to start a new UI project. 🚀")]))
        return True
    
    words = text.lower().split()
    if (len(words) < 5 and any(p in text.lower() for p in ["make", "build", "create", "ui"])) or len(words) < 2:
        await ctx.send(sender, ChatMessage(content=[TextContent(type="text", text="🤔 **How should I refine your UI?** Try: *'Make the header blue'*.")]))
        return True
    return False

async def _execute_thought(
    ctx: Context, 
    sender: str, 
    user_id: str,
    project_name: str,
    image_b64: str = "", 
    image_url: str = "", 
    text_feedback: str = "", 
    agent: Any = None,
    reset_memory: bool = False,
    **kwargs
):
    # Resolve absolute path to avoid relative resolution issues
    project_path = (SHOWROOM_DIR / user_id / project_name).resolve()
    logger.info(f"📁 [MockUIAgent] Syncing files to: {project_path}")
    
    project_path.mkdir(parents=True, exist_ok=True)
    _ensure_vite_project(project_path)
    start_showroom_provider(project_path)
    agent._hosting_started = True

    # Emit early loading status WITH the starting link
    preview_url = f"http://localhost:{PREVIEW_PORT}"
    init_msg = (
        f"🚀 **Initializing Pipeline...**\n\n"
        f"🌐 **Preview Live:** {preview_url}\n\n"
        f"Hang tight! The Architect and Coder are now crafting your UI from the RAG Patterns. "
        f"The preview will update automatically as they work."
    )
    await ctx.send(sender, ChatMessage(content=[TextContent(type="text", text=init_msg)]))

    # ZIP Logic Interceptor (Instant Export)
    query_lower = text_feedback.lower()
    export_keywords = ["download ui", "export code", "zip", "download project", "download the project", "export project"]
    if any(phrase in query_lower for phrase in export_keywords):
        logger.info(f"[MockUIAgent] 📦 Instant Export triggered for query: '{text_feedback}'")
        download_url = create_and_upload_zip(str(project_path), f"{project_name}_export")
        msg = f"📦 **Export Ready!** Use the link below to download your full React source code:\n\n{download_url}" if download_url else "❌ ZIP Export failed."
        await ctx.send(sender, ChatMessage(content=[TextContent(type="text", text=msg)]))
        return

    try:
        async def _send_status(message: str):
            try:
                import uuid
                # Force unique ID to prevent 'overwriting' deduplication in ASI1
                status_msg = ChatMessage(content=[TextContent(text=message)])
                status_msg.msg_id = str(uuid.uuid4())
                await ctx.send(sender, status_msg)
            except: pass

        # --- STEP 1: Execute the AI Brain (LangGraph) ---
        final_state = await agent._llm_workflow.run(
            user_id=user_id, project_name=project_name, 
            image_b64=image_b64, 
            image_url=image_url, analysis_text=kwargs.get("analysis_text", ""), text_feedback=text_feedback, 
            session_id=sender,
            reset_memory=reset_memory,
            project_path=str(project_path), # PASS PATH TO GRAPH (FOR INCREMENTAL SINKING)
            progress_callback=_send_status,
        )
        
        # --- THE SINK IS NOW HANDLED INCREMENTALLY BY THE GRAPH ---
        
        logger.info(f"[MockUIAgent] Build complete for {project_name}.")
        
        logger.info(f"[MockUIAgent] Thinking complete for {project_name}. Sending final result.")
        
        passed = final_state.get("__passed__", False)
        critique = final_state.get("critique_feedback", "")
        
        # UI Build Complete Status message
        status_icon = "✅" if passed else "⚠️"
        msg = f"{status_icon} **UI Build Complete!** (Project: {project_name})\n\n" \
              f"🌐 **Preview Live:** http://localhost:{PREVIEW_PORT}\n"
        
        msg += f"\n---\n**💡 Pro-Tip:** Say \"Download ZIP\" or \"Export code\" to get the project archive."
              
        if critique:
            msg += f"\n---\n**📝 Note from Critic:**\n{critique}"
            
        import uuid
        final_msg = ChatMessage(content=[TextContent(text=msg)])
        final_msg.msg_id = str(uuid.uuid4())
        await ctx.send(sender, final_msg)
        
    except Exception as e:
        import uuid
        logger.error(f"❌ Brain error: {e}")
        err_msg = ChatMessage(content=[TextContent(text=f"❌ Error: {e}")])
        err_msg.msg_id = str(uuid.uuid4())
        await ctx.send(sender, err_msg)

def clear_project_dir(sender: str, project_name: str):
    project_path = SHOWROOM_DIR / sender / project_name
    if not project_path.exists(): return
    logger.info(f"Total Reset: Wiping {project_path}")
    stop_showroom_provider()
    
    import time, uuid
    time.sleep(0.1)  # allow Vite process to release handles
    
    trash_path = SHOWROOM_DIR / sender / f".trash_{uuid.uuid4().hex}"
    try:
        project_path.rename(trash_path)
        shutil.rmtree(trash_path, ignore_errors=True)
    except:
        # Fallback: forcefully delete contents (like src/) even if the root folder is locked by an orphaned Node process
        for item in project_path.iterdir():
            try:
                if item.is_dir():
                    shutil.rmtree(item, ignore_errors=True)
                else:
                    item.unlink(missing_ok=True)
            except:
                pass
