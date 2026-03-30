# 🎨 Iterative Whiteboard-to-Code Validator (Modular)

An autonomous LangGraph agent that converts wireframes into clean React/Tailwind code, with a Fetch.ai uAgent wrapper for ASI1 connectivity.

```
Wireframe ─► [ ASI1 Bridge ] ─► [ Brain Agent ] ─► [ Showroom ]
```

---

## Technical Stack & Modular Logic

- **Brain (`brain/`)**: The core LangGraph agent. It contains the thinking process (logic), the abilities (skills), and the memory (state).
- **Bridge (`bridge/`)**: The connectivity layer. A Fetch.ai `uAgent` wrapper that makes the Brain accessible via the ASI1 interface.
- **Showroom (`showroom/`)**: The delivery layer. A live-generated gallery of your UI previews.
- **Gateway (`gateway/`)**: The infrastructure layer. A background HTTP server that serves the showroom.

---

## Setup & Run

### 1 — Prerequisites
- Python 3.10+
- Google API Key (Gemini 2.5 Flash)

### 2 — Install & Configure
```powershell
pip install -r requirements.txt
playwright install chromium
Copy-Item .env.example .env
# Fill in GOOGLE_API_KEY and AGENT_SEED in .env
```

### 3 — Launch the Orchestrator
```powershell
python main.py
```

This single command starts the Brain, the Gateway, and the ASI1 Bridge.

---

## Project Structure

```
Mock-ui Agent/
├── main.py                # Single-click entry point
├── models.py              # Shared communication models
├── .env                  # Project configuration
├── brain/                 # --- Core Agent Logic ---
│   ├── agent.py           # BrainAgent (LangGraph interface)
│   ├── logic.py           # Thinking process (StateGraph)
│   ├── skills.py          # Abilities (Coder, Renderer, Critic)
│   └── state.py           # Memory (State Definition)
├── bridge/                # --- Connectivity Bridge ---
│   └── asi1_uagent.py     # ASI1 / uAgents wrapper
├── gateway/               # --- Infrastructure ---
│   └── provider.py        # Showroom delivery (HTTP server)
└── showroom/              # --- Output Gallery ---
    └── index.html         # Live-generated UI preview
```

---

## Usage (ASI1)
Message your agent on [ASI1.ai](https://asi1.ai) with an image or text description to trigger the iterative validation loop.
