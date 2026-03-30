"""
communication/asi1_uagent.py
--------------------
Unified MockUIAgent Bridge for ASI1.
Delegates heavy processing to modular handlers.
"""

import logging
import os
import stripe
from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement, ChatMessage, chat_protocol_spec
)
from uagents_core.contrib.protocols.payment import (
    CommitPayment, CompletePayment, RejectPayment, payment_protocol_spec
)

from core.workflow import LLMWorkflow
from communication.handlers import process_chat_message, stop_showroom_provider
from hosting.provider import SHOWROOM_DIR

logger = logging.getLogger(__name__)

# Stripe Global Config
stripe.api_key = os.getenv("STRIPE_API_KEY")
STRIPE_PUBLISHABLE_KEY = os.getenv("STRIPE_PUBLISHABLE_KEY")

class MockUIAgent:
    """
    A uAgent wrapper for the Whiteboard-to-Code Validator.
    Orchestrates specialized and standard chat protocols using modular handlers.
    """

    def __init__(self):
        self._llm_workflow = LLMWorkflow()
        self._seed = os.getenv("AGENT_SEED", "mock_ui_agent_default_seed_1")
        self._port = int(os.getenv("AGENT_PORT", "8000"))
        
        # In-memory session tracking for paid/pending states
        self._pending_conflicts = {}      # {sender: conflict_data}
        self._active_projects = {}        # {sender_address: project_slug}
        self._session_project_cache = {}  # {sender: current_naming_intent_slug}
        self._pending_after_payment = {} # sender -> {msg: ChatMessage, project_name: str}
        self._paid_actions = {}       # sender -> action_name (temp flag)
        self._hosting_started = False # Track if showroom server is live
        self._seen_msgs = set()       # Track msg_id for deduplication

        # Initialize the primary uAgent
        self._agent = Agent(
            name="mock-ui-agent",
            seed=self._seed,
            port=self._port,
            mailbox=True
        )

        # -- Protocol: Standard ASI1 Chat Protocol --
        self._chat_protocol = Protocol(spec=chat_protocol_spec)
        
        @self._chat_protocol.on_message(model=ChatMessage)
        async def handle_chat_message(ctx: Context, sender: str, msg: ChatMessage):
            # 1. Deduplication: Don't process the same message twice (Mailbox re-delivery)
            msg_id = getattr(msg, "msg_id", None)
            if msg_id:
                if msg_id in self._seen_msgs:
                    logger.debug(f"⏭️ Skipping duplicate message: {msg_id}")
                    return
                self._seen_msgs.add(msg_id)
            
            # 2. Delegate to handlers.py
            await process_chat_message(ctx, sender, msg, self)

        @self._chat_protocol.on_message(model=ChatAcknowledgement)
        async def handle_chat_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
            logger.info(f"Chat acknowledgement received from {sender}")

        # -- Protocol: Payment Protocol --
        self._payment_protocol = Protocol(spec=payment_protocol_spec, role="seller")

        @self._payment_protocol.on_message(model=CommitPayment)
        async def handle_commit_payment(ctx: Context, sender: str, msg: CommitPayment):
            # Verify via Stripe retrieve
            stripe_session_id = msg.transaction_id
            verified = False
            try:
                session = stripe.checkout.Session.retrieve(stripe_session_id)
                if session.payment_status == "paid":
                    verified = True
                    logger.info(f"✅ Payment verified for {sender}: {session.metadata.get('action')}")
            except Exception as e:
                logger.error(f"❌ Stripe verification error: {e}")

            if verified:
                await ctx.send(sender, CompletePayment(transaction_id=msg.transaction_id))
                
                # Resume the deferred UI work if it exists
                if sender in self._pending_after_payment:
                    deferred = self._pending_after_payment.pop(sender)
                    project_name = deferred.get("project_name") # Retreive from memory
                    action = session.metadata.get("action")
                    
                    logger.info(f"💳 Payment Metadata: action={action}, project_name={project_name}")
                    
                    if project_name:
                        self._hosting_started = True 
                    
                    # 3. For Export: Set a temp flag so export-gate is bypassed
                    if action == "download_project":
                        self._paid_actions[sender] = "download_project"
                    
                    # 4. Re-process the original message now that payment is cleared
                    await process_chat_message(ctx, sender, deferred["msg"], self)
            else:
                await ctx.send(sender, RejectPayment(reason="Unverified"))

        @self._payment_protocol.on_message(model=RejectPayment)
        async def handle_payment_rejection(ctx: Context, sender: str, msg: RejectPayment):
            logger.warning(f"⚠️ Payment rejected by {sender}: {msg.reason}")
            if sender in self._pending_after_payment:
                deferred = self._pending_after_payment.pop(sender)
                p_name = deferred.get("project_name")
                if p_name:
                    p_path = (SHOWROOM_DIR / sender / p_name).resolve()
                    if p_path.exists():
                        import shutil
                        shutil.rmtree(p_path)
                        logger.info(f"🗑️ Cleaned up unpaid project folder: {p_path}")

        # Include protocols
        self._agent.include(self._chat_protocol, publish_manifest=True)
        self._agent.include(self._payment_protocol, publish_manifest=True)

        @self._agent.on_event("startup")
        async def on_startup(ctx: Context):
            logger.info(f"🎨 Agent started at {self._agent.address}")
            from uagents.setup import fund_agent_if_low
            fund_agent_if_low(self._agent.wallet.address())

        @self._agent.on_event("shutdown")
        async def on_shutdown(ctx: Context):
            logger.info("🛑 Agent shutting down. Cleaning up showroom...")
            stop_showroom_provider()

    def run(self):
        """Start the agent and its associated showroom server."""
        self._agent.run()

# Instantiate the global agent for main.py import
mock_ui_bridge = MockUIAgent()
agent = mock_ui_bridge
