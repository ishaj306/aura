"""The AURA multi-agent orchestrator, built as a LangGraph StateGraph.

This is what turns four separate agents into one system. The graph defines the
flow of work and — crucially — a CONDITIONAL edge: the Critic can route the
report back to the Analyst for revision, creating a self-correction loop.

    START -> plan -> research -> analyze -> critique --approve--> END
                                     ^                  |
                                     |                  | revise
                                     +------ revise <---+
"""

from __future__ import annotations

import operator
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph

from . import agent
from .config import MAX_REVISIONS
from .schemas import Critique, ResearchPlan, ResearchReport


class AuraState(TypedDict):
    """Shared state passed between agents. Each node returns updates to it."""

    question: str
    plan: ResearchPlan | None
    transcript: str
    report: ResearchReport | None
    critique: Critique | None
    revisions: int
    # `activity` accumulates across nodes via the operator.add reducer, so every
    # stage can append to the live progress log without clobbering earlier steps.
    activity: Annotated[list[str], operator.add]


# --- Nodes: each is one agent doing one job -------------------------------


def plan_node(state: AuraState) -> dict:
    plan = agent.make_plan(state["question"])
    log = [f"PLANNER decomposed into {len(plan.sub_questions)} sub-questions"]
    log += [f"   → {q}" for q in plan.sub_questions]
    return {"plan": plan, "activity": log}


def research_node(state: AuraState) -> dict:
    tool_calls, transcript = agent.gather_evidence(state["plan"])
    log = [f"RESEARCHER made {len(tool_calls)} tool calls"]
    log += [f"   → {c}" for c in tool_calls]
    return {"transcript": transcript, "activity": log}


def analyze_node(state: AuraState) -> dict:
    report = agent.write_report(state["question"], state["transcript"])
    return {"report": report, "activity": ["ANALYST wrote draft report"]}


def critique_node(state: AuraState) -> dict:
    critique = agent.critique_report(
        state["question"], state["transcript"], state["report"]
    )
    verdict = critique.verdict.upper()
    log = [f"CRITIC verdict: {verdict} ({len(critique.issues)} issues)"]
    log += [f"   - {i}" for i in critique.issues]
    return {"critique": critique, "activity": log}


def revise_node(state: AuraState) -> dict:
    report = agent.write_report(
        state["question"], state["transcript"], critique=state["critique"]
    )
    n = state["revisions"] + 1
    return {
        "report": report,
        "revisions": n,
        "activity": [f"ANALYST revised report (revision {n})"],
    }


# --- The conditional edge: the self-correction decision -------------------


def route_after_critique(state: AuraState) -> str:
    """Send the report back for revision, or finish."""
    if state["critique"].verdict == "revise" and state["revisions"] < MAX_REVISIONS:
        return "revise"
    return END


def build_graph():
    """Wire the agents into a compiled, runnable graph."""
    g = StateGraph(AuraState)

    g.add_node("plan", plan_node)
    g.add_node("research", research_node)
    g.add_node("analyze", analyze_node)
    g.add_node("critique", critique_node)
    g.add_node("revise", revise_node)

    g.add_edge(START, "plan")
    g.add_edge("plan", "research")
    g.add_edge("research", "analyze")
    g.add_edge("analyze", "critique")
    g.add_conditional_edges("critique", route_after_critique, ["revise", END])
    g.add_edge("revise", "critique")  # revised draft gets re-reviewed

    return g.compile()
