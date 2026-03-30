# 🎨 Sketch-to-UI Agent (Modular ASI1)

An autonomous LangGraph-powered AI agent that converts **UI sketches, wireframes, and whiteboard drawings** into clean, functional React/Tailwind code. Wrapped in a Fetch.ai `uAgent` for seamless connectivity with the ASI1 ecosystem.

```mermaid
graph LR
    User[Sketch/Text] --> Bridge[ASI1 uAgent Bridge]
    Bridge --> Workflow[LangGraph Workflow]
    subgraph "Core Agent Brain"
        Workflow --> Designer[Designer Agent]
        Designer --> RAG[(ChromaDB RAG)]
        Workflow --> Coder[Coder Agent]
        Coder --> Tracker[Dependency Tracker]
        Workflow --> Critic[Critic Agent]
    end
    Workflow --> Export[ZIP Export / Hosting]
    Export --> User
```

---

## 🚀 Key Features

- **Multi-Agent Orchestration**: Specialized agents for design, coding, and quality assurance.
- **RAG-Powered Design**: Uses **ChromaDB** to retrieve real-world UI patterns and best practices.
- **Iterative Refinement**: The "Critic" agent reviews generated code and sends it back for fixes until it meets quality standards.
- **Live Showroom**: Automatic hosting of generated UIs with a unique per-user URL.
- **Stripe Integration**: Built-in support for paid project downloads.
- **Universal Connection**: Connects to the **ASI1.ai** interface via the Decentralized Agents (uAgents) protocol.

---

## 🛠️ Tech Stack

- **Framework**: [uAgents](https://fetch.ai/uagents) (Fetch.ai)
- **Orchestration**: [LangGraph](https://langchain-ai.github.io/langgraph/) & LangChain
- **LLM**: Google Gemini 1.5/2.0 Flash
- **Vector DB**: [ChromaDB](https://www.trychroma.com/)
- **Hosting**: [FastAPI](https://fastapi.tiangolo.com/) & [Uvicorn](https://www.uvicorn.org/)
- **Styling**: Tailwind CSS (Pre-configured in generator)

---

## 📂 Project Structure

```text
Sketch-to-UI-Agent/
├── main.py                # Main entry point (Orchestrator)
├── requirements.txt       # Unified Python dependencies
├── .env.example           # Configuration template
├── communication/         # --- Connectivity Layer ---
│   ├── asi1_uagent.py     # Main uAgent bridge for ASI1
│   ├── handlers.py        # Message & Payment processing logic
│   └── export.py          # Project packaging & ZIP upload
├── core/                  # --- Brain & Logic ---
│   ├── workflow.py        # LangGraph Workflow Manager
│   ├── logic.py           # StateGraph definition & Node routing
│   ├── state.py           # Shared agent memory (AgentState)
│   ├── rag/               # RAG: UI Patterns & Vector Search
│   │   ├── chroma_store.py# ChromaDB client & Queries
│   │   └── seed_db.py     # Database population script
│   └── skill_agents/      # Modular specialized sub-agents
│       ├── designer.py    # Architecture & UI Blueprint
│       ├── coder.py       # Code Implementation (React/Tailwind)
│       └── critic.py      # Quality Control & Linter
└── hosting/               # --- Delivery Layer ---
    └── provider.py        # Dynamic hosting for project previews
```

---

## ⚙️ Setup & Installation

### 1. Prerequisites
- Python **3.10+**
- [Google Gemini API Key](https://aistudio.google.com/apikey)
- Node.js (Optional, only needed if running local builds)

### 2. Install Dependencies
```powershell
pip install -r requirements.txt
playwright install chromium
```

### 3. Configure Environment
Copy the example environment file and fill in your keys:
```powershell
cp .env.example .env
```
*Required fields:* `GOOGLE_API_KEY`, `AGENT_SEED`, `STRIPE_API_KEY`.

### 4. Initialize Vector Database
Populate the local pattern library for the RAG system:
```powershell
python core/rag/seed_db.py
```

### 5. Launch the Agent
```powershell
python main.py
```
This single command starts the uAgent bridge, the internal LangGraph workflow, and the local hosting provider.

---

## 💬 Usage

1. **Connect via ASI1**: Message your agent on [ASI1.ai](https://asi1.ai).
2. **Send a Sketch**: Upload an image of a whiteboard layout or provide a detailed text description.
3. **Iterative Feedback**: The agent will generate a blueprint first, then the code. You can ask for modifications (e.g., "Make the sidebar dark mode" or "Move the CTA button to the top").
4. **Download**: Once satisfied, the agent can provide a direct download link for the full project ZIP.

---

## ⚖️ License

MIT License - Created for the Fetch.ai ASI1 Ecosystem.
