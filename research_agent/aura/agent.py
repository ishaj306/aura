"""The individual AURA agents (pipeline stages).

Each function here is ONE specialist. The LangGraph orchestrator in graph.py
wires them together into a team: Planner -> Researcher -> Analyst -> Critic
(with a revision loop). Keeping them as plain functions makes each one easy to
test and reason about in isolation.
"""

from __future__ import annotations

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.prebuilt import create_react_agent

from .config import MAX_AGENT_STEPS
from .llm import get_llm
from .schemas import Critique, ResearchPlan, ResearchReport
from .tools import ALL_TOOLS

# ---------------------------------------------------------------------------
# 1. PLANNER — decompose the question into research angles
# ---------------------------------------------------------------------------

PLANNER_PROMPT = """\
You are the PLANNER for AURA, an India-focused research analyst.
Break the user's question into a short research plan: restate what they really
want to know, then list 3-5 specific, answerable sub-questions that together
would let a researcher answer it rigorously. Prefer angles that need real data
(figures, sources, comparisons) over opinion.

QUESTION: {question}"""


def make_plan(question: str) -> ResearchPlan:
    llm = get_llm(temperature=0.0).with_structured_output(ResearchPlan)
    return llm.invoke(PLANNER_PROMPT.format(question=question))


# ---------------------------------------------------------------------------
# 2. RESEARCHER — the tool-using ReAct agent that gathers evidence
# ---------------------------------------------------------------------------

RESEARCH_SYSTEM_PROMPT = """\
You are the RESEARCHER for AURA, an evidence-first, India-focused analyst.
You are given a research plan. Work through the sub-questions.

Rules:
- Prefer TOOLS over your own memory for any fact, statistic, or number.
  search_documents FIRST for anything that might be in the internal/local
  document library, web_search for current/real-world data, wikipedia_lookup
  for stable background, calculator for EVERY arithmetic step (never do math
  in your head).
- Gather concrete figures WITH their source URLs before concluding.
- Actively look for evidence on BOTH sides; do not invent statistics.
When done, write concise notes summarizing what you found for each sub-question."""


def gather_evidence(plan: ResearchPlan) -> tuple[list[str], str]:
    """Run the ReAct researcher over the plan. Returns (activity log, transcript)."""
    llm = get_llm()
    agent = create_react_agent(llm, ALL_TOOLS, prompt=RESEARCH_SYSTEM_PROMPT)

    directive = "RESEARCH PLAN\n" + f"Goal: {plan.interpretation}\n\nSub-questions:\n"
    directive += "\n".join(f"{i}. {q}" for i, q in enumerate(plan.sub_questions, 1))

    state = agent.invoke(
        {"messages": [("user", directive)]},
        config={"recursion_limit": 2 * MAX_AGENT_STEPS + 1},
    )
    return _summarize_messages(state["messages"])


def _summarize_messages(messages: list) -> tuple[list[str], str]:
    activity: list[str] = []
    parts: list[str] = []
    for msg in messages:
        if isinstance(msg, HumanMessage):
            parts.append(f"DIRECTIVE:\n{msg.content}")
        elif isinstance(msg, AIMessage):
            for call in msg.tool_calls or []:
                args = ", ".join(f"{k}={v!r}" for k, v in call["args"].items())
                activity.append(f"{call['name']}({args})")
                parts.append(f"TOOL CALL: {call['name']}({args})")
            if msg.content:
                parts.append(f"RESEARCHER NOTES: {msg.content}")
        elif isinstance(msg, ToolMessage):
            parts.append(f"RESULT ({msg.name}): {msg.content}")
    return activity, "\n\n".join(parts)


# ---------------------------------------------------------------------------
# 3. ANALYST — compile the notes into a structured report
# ---------------------------------------------------------------------------

ANALYST_PROMPT = """\
You are the ANALYST for AURA. Compile the researcher's notes into a formal,
structured report. Ground every finding in the notes; invent nothing.
- executive_summary: a direct 2-4 sentence answer.
- calculations: include any arithmetic from the notes.
- sources: extract every URL mentioned in the notes.
- confidence: honestly reflect how well the evidence supports the conclusion.
- limitations: name real gaps (missing data, conflicting sources, recency).

QUESTION:
{question}

RESEARCHER NOTES:
{transcript}"""

REVISION_SUFFIX = """\

A CRITIC reviewed your previous draft and requires revisions. Address every
point below. Do not add claims the notes don't support; if the notes lack
evidence, soften the claim and say so in limitations instead.

CRITIC'S ISSUES:
{issues}

CRITIC'S INSTRUCTIONS:
{suggestions}"""


def write_report(
    question: str, transcript: str, critique: Critique | None = None
) -> ResearchReport:
    llm = get_llm(temperature=0.0).with_structured_output(ResearchReport)
    prompt = ANALYST_PROMPT.format(question=question, transcript=transcript)
    if critique is not None:
        prompt += REVISION_SUFFIX.format(
            issues="\n".join(f"- {i}" for i in critique.issues),
            suggestions="\n".join(f"- {s}" for s in critique.suggestions),
        )
    return llm.invoke(prompt)


# ---------------------------------------------------------------------------
# 4. CRITIC — review the draft and decide approve/revise
# ---------------------------------------------------------------------------

CRITIC_PROMPT = """\
You are the CRITIC for AURA — a skeptical peer reviewer. Scrutinize the draft
report against the researcher's notes. Look hard for:
- claims not supported by the notes (hallucination),
- missing counter-evidence or one-sidedness,
- overconfidence given the evidence,
- weak, biased, or missing sources.

Be demanding but fair. If the report is genuinely sound and well-grounded,
verdict = "approve". If it has real, fixable problems, verdict = "revise" and
give concrete suggestions. Do not nitpick style.

QUESTION:
{question}

RESEARCHER NOTES:
{transcript}

DRAFT REPORT:
{report}"""


def critique_report(
    question: str, transcript: str, report: ResearchReport
) -> Critique:
    llm = get_llm(temperature=0.0).with_structured_output(Critique)
    return llm.invoke(
        CRITIC_PROMPT.format(
            question=question,
            transcript=transcript,
            report=report.model_dump_json(indent=2),
        )
    )
