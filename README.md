# AURA — Autonomous Understanding & Research Agent

A multi-agent AI research analyst: a team of specialized LLM agents that **plan a
question, research it with tools, draft a report, and critically review each
other's work** before producing a structured, sourced answer.

Built with **LangChain + LangGraph** on **Google Gemini**.

> 📂 Full project docs, architecture diagram, and run instructions:
> [`research_agent/README.md`](research_agent/README.md)

This top-level file is my **learning log** — the tech I used and what I actually
took away from building it.

---

## What AURA does

Ask it something like *"Are electric vehicles actually reducing India's carbon
emissions, given the coal-heavy grid?"* and instead of one model guessing, a
pipeline of agents runs:

```
Planner → Researcher → Analyst → Critic → (revise?) → Structured Report
```

- **Planner** breaks the question into sub-questions
- **Researcher** decides which tools to call (web search, Wikipedia, calculator,
  or RAG over my own documents) and gathers evidence
- **Analyst** compiles a typed report
- **Critic** reviews it for weak sources / unsupported claims and can send it
  back for revision (a real self-correction loop)

There's a CLI and a live-streaming web UI.

---

## Tech stack

| Technology | Role in the project | What I learned from it |
|-----------|--------------------|------------------------|
| **Python 3.13** | Everything | Packaging a real project (not one script) with `uv` |
| **LangChain** | LLM framework, tool abstraction | How `@tool` + `bind_tools` turn a model into an agent |
| **LangGraph** | Multi-agent orchestration | Building a `StateGraph` with nodes, edges, and conditional loops |
| **Google Gemini** (`langchain-google-genai`) | The reasoning model | Tool/function calling; model APIs change and retire |
| **Pydantic v2** | Structured output | Forcing the model to return validated JSON, not free text |
| **Gemini embeddings + `InMemoryVectorStore`** | RAG | Turning documents into searchable vectors |
| **Flask + Server-Sent Events** | Web UI backend | Streaming agent progress to the browser live |
| **Vanilla HTML/CSS/JS** | Front end | A clean UI with no framework |
| **ddgs, wikipedia, pypdf** | Tools / loaders | Wiring real external data sources into an agent |

---

## What I learned (the real takeaways)

### 1. An "agent" is not a chatbot
The model **cannot run code**. It only *requests* a tool call — my application
executes the function and hands the result back. That request→execute→return
loop *is* the agent. Once I saw `tool_calls` come back with empty text content,
it clicked.

### 2. Tool descriptions are the interface
The model decides *when* to call a tool purely from its name, type hints, and
docstring. A vague docstring = a tool the model never uses. The prompt engineering
that matters most lives in the tool definitions, not the system prompt.

### 3. Multi-agent > one big prompt
One model doing everything reads like "a model answered." Splitting the work into
Planner / Researcher / Analyst / **Critic** — where one agent can *reject and
send back* another's output — is what makes it feel like a system. LangGraph's
conditional edges are how you express "if the critic says revise, loop back."

### 4. RAG = retrieve, don't stuff
You can't paste a 200-page PDF into a prompt. RAG splits documents into chunks,
embeds them as vectors, and retrieves only the passages relevant to the question
— by **meaning**, not keywords. I proved this when a query for *"plug in cars at
night"* matched a document that said *"overnight charging,"* with zero shared
words.

### 5. Structured output makes AI usable by other software
A Pydantic schema turns a wall of text into `{confidence, key_findings,
sources, ...}` that a UI or database can consume. This is the difference between
a demo and something a real app can build on.

### 6. Engineering lessons that weren't in any tutorial
- **Secrets discipline:** `.env` must be gitignored *before* the first `git add`,
  and I scan the committed tree for keys before every push.
- **Safe evaluation:** I used an AST-based calculator instead of `eval()` — never
  run model output as code.
- **Free-tier economics are real:** each research run makes 7–10 model calls, so
  a "20 requests/day" model dies in ~3 runs. I switched to a flash-lite model and
  learned that *agentic apps multiply your API usage*.
- **Models get retired:** `gemini-2.0-flash` returned a 404 mid-project. I moved
  to the `-latest` alias so it won't rot again.
- **Platform gotchas:** Windows' cp1252 console can't print Unicode, so I force
  UTF-8 stdout.

---

## Debugging war stories (things that actually broke)

| Symptom | Root cause | Fix |
|--------|-----------|-----|
| `404 NOT_FOUND` on the model | `gemini-2.0-flash` was retired | Use `gemini-flash-latest` alias |
| `UnicodeEncodeError` on print | Windows cp1252 console | `sys.stdout.reconfigure(encoding="utf-8")` |
| `429 RESOURCE_EXHAUSTED` | Free-tier daily quota (each run = many calls) | Default to a flash-lite model + retries |
| `git push` rejected | Repo wasn't created empty (auto README) | `git push --force-with-lease` over the boilerplate |

Every one of these is a real thing that happens in production AI apps — not a
toy-project problem.

---

## Roadmap

- [x] Tool-using research agent with structured reports
- [x] RAG over my own PDFs / notes
- [x] Multi-agent pipeline with a critic → revise loop
- [x] Live-streaming web UI
- [ ] Deployment
- [ ] **Next project:** an NLP scam/fraud classifier (training my own model, not
  just calling an API)

---

*Built as a hands-on way to learn agentic AI — LangChain, LangGraph, RAG, and
what it actually takes to make an LLM do reliable work.*
