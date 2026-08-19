"""Render a ResearchReport for the terminal and as Markdown."""

from __future__ import annotations

from .schemas import ResearchReport

_LINE = "─" * 60


def _section(title: str) -> str:
    return f"\n{title}\n{_LINE}"


def to_markdown(report: ResearchReport) -> str:
    """Render the report as a Markdown document (good for saving/README demos)."""
    md: list[str] = [f"# Research Report: {report.research_question}\n"]

    md.append("## Executive Summary\n")
    md.append(report.executive_summary + "\n")

    if report.key_findings:
        md.append("## Key Findings\n")
        md += [f"{i}. {f}" for i, f in enumerate(report.key_findings, 1)]
        md.append("")

    if report.evidence:
        md.append("## Evidence\n")
        md += [f"- {e}" for e in report.evidence]
        md.append("")

    if report.calculations:
        md.append("## Calculations\n")
        md += [
            f"- {c.description}: `{c.expression}` = **{c.result}**"
            for c in report.calculations
        ]
        md.append("")

    if report.limitations:
        md.append("## Limitations\n")
        md += [f"- {l}" for l in report.limitations]
        md.append("")

    md.append("## Confidence\n")
    md.append(f"**{report.confidence:.0%}**\n")

    if report.sources:
        md.append("## Sources\n")
        md += [f"- {s}" for s in report.sources]
        md.append("")

    return "\n".join(md)


def render_terminal(report: ResearchReport) -> str:
    """Render a boxed, human-readable report for the console."""
    out: list[str] = []

    out.append(_section("RESEARCH QUESTION"))
    out.append(report.research_question)

    out.append(_section("EXECUTIVE SUMMARY"))
    out.append(report.executive_summary)

    if report.key_findings:
        out.append(_section("KEY FINDINGS"))
        out += [f"  {i}. {f}" for i, f in enumerate(report.key_findings, 1)]

    if report.evidence:
        out.append(_section("EVIDENCE"))
        out += [f"  • {e}" for e in report.evidence]

    if report.calculations:
        out.append(_section("CALCULATIONS"))
        out += [
            f"  • {c.description}: {c.expression} = {c.result}"
            for c in report.calculations
        ]

    if report.limitations:
        out.append(_section("LIMITATIONS"))
        out += [f"  • {l}" for l in report.limitations]

    out.append(_section("CONFIDENCE"))
    bar_len = 20
    filled = round(report.confidence * bar_len)
    bar = "█" * filled + "░" * (bar_len - filled)
    out.append(f"  {bar}  {report.confidence:.0%}")

    if report.sources:
        out.append(_section("SOURCES"))
        out += [f"  • {s}" for s in report.sources]

    return "\n".join(out)
