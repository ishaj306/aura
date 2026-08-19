# AURA — Autonomous Understanding & Research Agent

> A **multi-agent research analyst**: a team of specialized LLM agents that plan,
> research with tools, draft, and **critically review each other's work** before
> producing a structured report — orchestrated with LangGraph on Google Gemini.

AURA is not a chatbot wrapper. Given a question like *"Is India's push for Aadhaar
biometric authentication in colleges a net cybersecurity risk?"*, a **Planner**
decomposes it, a tool-using **Researcher** gathers real-world evidence, an
**Analyst** drafts a typed report, and a **Critic** reviews it — with the power to
send it back for revision. The pipeline is a LangGraph state machine with a
self-correction loop, not a single model call.

---

## The problem

Vanilla LLM apps answer from frozen training data alone. They can't fetch current
figures, and they hallucinate arithmetic. That makes them unreliable for anything
analytical.

## The solution

AURA gives the model **tools** and a **reasoning loop**. The model requests a tool;
the app executes it and feeds the result back; the model reasons over real data.
The final answer is emitted as **structured JSON**, so downstream software (a UI,
an API, a database) can consume it.

---

## Architecture

A LangGraph `StateGraph` routes work between four specialist agents. The Critic's
conditional edge can loop the report back to the Analyst for revision.

```
          ┌─────────┐   ┌────────────┐   ┌──────────┐   ┌─────────┐
 QUESTION │ PLANNER │──▶│ RESEARCHER │──▶│ ANALYST  │──▶│ CRITIC  │
          │decompose│   │ ReAct +    │   │ draft    │   │ review  │
          │into sub-│   │ tools      │   │ typed    │   │ approve │
          │questions│   │            │   │ report   │   │ /revise │
          └─────────┘   └─────┬──────┘   └──────────┘   └────┬────┘
                              │               ▲              │
                        ┌─────┴─────┐         │   revise     │ verdict?
                        ▼     ▼     ▼         └──────────────┤
                   Calculator Web  Wikipedia       approve   │
                   (safe AST) srch (summary)                 ▼
                                                      ResearchReport
                                                       (.md + .json)
```

**The agent team** (each is one function in [`aura/agent.py`](aura/agent.py),
wired together in [`aura/graph.py`](aura/graph.py)):

| Agent | Job | Mechanism |
|-------|-----|-----------|
| **Planner** | Decompose the question into 3–5 research sub-questions | `with_structured_output(ResearchPlan)` |
| **Researcher** | Gather evidence, choosing tools itself | `create_react_agent` + tools |
| **Analyst** | Compile notes into a typed report | `with_structured_output(ResearchReport)` |
| **Critic** | Review for hallucination, bias, weak sources | `with_structured_output(Critique)` |

The **Critic → Analyst revision loop** is a genuine self-correction cycle: if the
Critic returns `verdict="revise"`, the Analyst rewrites the report addressing each
issue, then it's re-reviewed (capped by `AURA_MAX_REVISIONS`).

---

## Tools

| Tool | What it does | Why it matters |
|------|--------------|----------------|
| `calculator` | Evaluates arithmetic via a **safe AST evaluator** (no `eval()`) | Exact numbers; no hallucinated math; shows security awareness |
| `web_search` | Live DuckDuckGo results + source URLs (no API key) | Current, real-world data |
| `wikipedia_lookup` | Encyclopedic summaries (no API key) | Stable background/definitions |
| `search_documents` | **RAG** over your local PDFs/notes (Gemini embeddings + vector search) | Research private/internal documents the web doesn't have |

Every tool degrades gracefully — a failed lookup returns an error string the agent
can reason about, and it self-reports the gap in the report's *Limitations*.

---

## Structured output

The agent's final product is a typed `ResearchReport`:

```json
{
  "research_question": "...",
  "executive_summary": "...",
  "key_findings": ["..."],
  "evidence": ["..."],
  "calculations": [{"description": "...", "expression": "2900 * 0.08", "result": "232.0"}],
  "limitations": ["..."],
  "confidence": 0.95,
  "sources": ["https://..."]
}
```

---

## Quickstart

```bash
# 1. Install deps (from the repo root — uses the existing uv environment)
uv sync

# 2. Add your Gemini key to a .env file at the repo root
#    Get a free key: https://aistudio.google.com/apikey
echo "google-gemini-api=YOUR_KEY" > ../.env

# 3. (Optional) Index your own documents for RAG
#    Drop PDFs/txt/md into documents/, then build the searchable index:
python ingest.py

# 4. Run it — CLI
python main.py "Analyze whether EVs are actually reducing carbon emissions in India"

# ...or the web UI
python server.py     # then open http://localhost:5001
```

Reports print to the terminal and save to `reports/` as Markdown + JSON.

### Web UI

`python server.py` serves a lightweight HTML/CSS/JS front end (no framework) at
`http://localhost:5001`. The backend streams the pipeline over **Server-Sent
Events**, so the browser shows each agent's activity live — Planner → Researcher
→ Analyst → Critic — before rendering the structured report.

### RAG: research your own documents

AURA can research a private document library, not just the web:

1. Put `.pdf` / `.txt` / `.md` files in `documents/`.
2. Run `python ingest.py` — this loads, **chunks**, **embeds** (Gemini
   `gemini-embedding-001`), and persists a vector index to `index/`.
3. Ask a question; the Researcher agent calls `search_documents` on its own when
   the answer is likely in your docs, retrieving the most semantically relevant
   passages (not keyword matches) and citing the source file.

### Configuration (optional, via env vars)

| Variable | Default | Purpose |
|----------|---------|---------|
| `AURA_MODEL` | `gemini-flash-latest` | Gemini model (pin e.g. `gemini-3.5-flash` for reproducibility) |
| `AURA_TEMPERATURE` | `0.2` | Lower = more analytical/repeatable |
| `AURA_MAX_STEPS` | `12` | Cap on agent tool-calling iterations |

---

## Project layout

```
research_agent/
├── aura/
│   ├── config.py      # env loading + model config
│   ├── llm.py         # builds the Gemini model (one place to swap models)
│   ├── tools.py       # calculator (safe), web search, wikipedia
│   ├── schemas.py     # Pydantic ResearchReport = the structured output
│   ├── agent.py       # ReAct research loop + structured synthesis
│   └── reporting.py   # terminal + Markdown rendering
├── main.py            # CLI entry point
└── reports/           # generated .md / .json reports
```

---

## Tech stack

**Python 3.13** · **LangChain 1.x** · **LangGraph** (ReAct agent) ·
**Google Gemini** (`langchain-google-genai`) · **Pydantic v2** (structured output) ·
Tool / function calling · DuckDuckGo & Wikipedia retrieval

---

## Roadmap

- [x] **Week 1** — Tool-using research agent with structured reports
- [x] **Week 2** — RAG: load PDFs → chunk → embed → vector store → retriever tool
- [x] **Week 3** — Multi-agent: Planner → Researcher → Analyst → Critic + revision loop
- [x] **Week 4a** — Web UI (Flask + SSE live streaming, vanilla HTML/CSS/JS)
- [ ] **Week 4b** — Deployment

---

## What this demonstrates

Multi-agent orchestration with a **LangGraph `StateGraph`** · a self-correction
(critic → revise) loop via conditional edges · autonomous tool selection ·
sequential function calling · safe code execution (AST calculator, no `eval`) ·
schema-constrained generation with Pydantic · live streaming of agent progress.
```
