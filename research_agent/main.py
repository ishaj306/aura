"""AURA command-line entry point (multi-agent pipeline).

Usage:
    python main.py "Are EVs actually cutting India's carbon emissions?"
    python main.py            # interactive prompt

Streams each agent's work live, then prints and saves the final report.
"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

from aura.graph import build_graph
from aura.reporting import render_terminal, to_markdown

# Windows consoles default to cp1252, which can't print the box-drawing
# characters / emoji this CLI uses. Force UTF-8 so output renders everywhere.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

REPORTS_DIR = Path(__file__).parent / "reports"

# Banners for each pipeline stage as it starts.
STAGE_BANNERS = {
    "plan": "PLANNER — decomposing the question",
    "research": "RESEARCHER — gathering evidence with tools",
    "analyze": "ANALYST — drafting the report",
    "critique": "CRITIC — reviewing the draft",
    "revise": "ANALYST — revising per critique",
}


def _save(report, question: str) -> Path:
    REPORTS_DIR.mkdir(exist_ok=True)
    slug = "".join(c if c.isalnum() else "-" for c in question.lower())[:50].strip("-")
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    base = REPORTS_DIR / f"{stamp}_{slug}"
    base.with_suffix(".md").write_text(to_markdown(report), encoding="utf-8")
    base.with_suffix(".json").write_text(
        report.model_dump_json(indent=2), encoding="utf-8"
    )
    return base


def main() -> None:
    question = " ".join(sys.argv[1:]).strip()
    if not question:
        question = input("Ask AURA a research question:\n> ").strip()
    if not question:
        print("No question given. Exiting.")
        return

    print(f"\n{'=' * 62}\nAURA MULTI-AGENT RESEARCH\n{'=' * 62}")
    print(f"Question: {question}\n")

    graph = build_graph()
    final_state: dict = {}

    # stream_mode="updates" yields {node_name: state_update} after each agent runs.
    for event in graph.stream(
        {"question": question, "revisions": 0, "activity": []},
        config={"recursion_limit": 50},
        stream_mode="updates",
    ):
        for node, update in event.items():
            print(STAGE_BANNERS.get(node, node))
            for line in update.get("activity", []):
                print(f"    {line}")
            print()
            final_state.update(update)

    report = final_state.get("report")
    if report is None:
        print("No report produced.")
        return

    print("=" * 62)
    print("FINAL RESEARCH REPORT")
    print("=" * 62)
    print(render_terminal(report))

    saved = _save(report, question)
    print(f"\n\nSaved: {saved.with_suffix('.md').name} (+ .json) in reports/")


if __name__ == "__main__":
    main()
