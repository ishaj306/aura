"""The structured shape of an AURA research report.

This Pydantic model is the whole point of "structured output": instead of a
blob of text, the model must return data that fits this schema. Downstream
code (a UI, an API, a database) can then consume it reliably.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ResearchPlan(BaseModel):
    """The Planner agent's decomposition of the question into research angles."""

    interpretation: str = Field(
        description="A one-sentence restatement of what the user really wants to know."
    )
    sub_questions: list[str] = Field(
        description="3-5 specific, answerable sub-questions that together cover the topic.",
        default_factory=list,
    )


class Critique(BaseModel):
    """The Critic agent's review of a draft report."""

    verdict: Literal["approve", "revise"] = Field(
        description="'approve' if the report is sound; 'revise' if it needs fixing."
    )
    strengths: list[str] = Field(
        description="What the draft does well.", default_factory=list
    )
    issues: list[str] = Field(
        description="Unsupported claims, missing counter-evidence, weak sources, "
        "or overconfidence found in the draft.",
        default_factory=list,
    )
    suggestions: list[str] = Field(
        description="Concrete instructions for how to fix each issue.",
        default_factory=list,
    )


class Calculation(BaseModel):
    """A single quantitative step AURA performed."""

    description: str = Field(description="What this calculation represents.")
    expression: str = Field(description="The arithmetic that was evaluated.")
    result: str = Field(description="The numeric result.")


class ResearchReport(BaseModel):
    """A structured analytical report answering the user's question."""

    research_question: str = Field(description="The question, restated clearly.")
    executive_summary: str = Field(
        description="2-4 sentence answer a busy reader could stop at."
    )
    key_findings: list[str] = Field(
        description="The most important, specific findings.", default_factory=list
    )
    evidence: list[str] = Field(
        description="Concrete facts/quotes/figures supporting the findings.",
        default_factory=list,
    )
    calculations: list[Calculation] = Field(
        description="Any math AURA did, with results.", default_factory=list
    )
    limitations: list[str] = Field(
        description="Caveats, gaps, or uncertainty in the analysis.",
        default_factory=list,
    )
    confidence: float = Field(
        description="0.0-1.0 confidence in the overall conclusion.",
        ge=0.0,
        le=1.0,
    )
    sources: list[str] = Field(
        description="URLs or references the analysis drew on.",
        default_factory=list,
    )
