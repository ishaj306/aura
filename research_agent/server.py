"""AURA web UI backend (Flask).

Serves the static frontend and a Server-Sent Events (SSE) endpoint that streams
the multi-agent pipeline live: each agent's activity is pushed to the browser as
it happens, then the final structured report.

Run:  python server.py   ->  open http://localhost:5001
"""

from __future__ import annotations

import json

from flask import Flask, Response, request, send_from_directory

from aura.graph import build_graph
from aura.reporting import to_markdown

app = Flask(__name__, static_folder="static", static_url_path="")
graph = build_graph()

STAGE_LABELS = {
    "plan": "Planner — decomposing the question",
    "research": "Researcher — gathering evidence with tools",
    "analyze": "Analyst — drafting the report",
    "critique": "Critic — reviewing the draft",
    "revise": "Analyst — revising per critique",
}


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.route("/api/research")
def research():
    question = request.args.get("q", "").strip()
    if not question:
        return Response(_sse("error", {"message": "Empty question."}),
                        mimetype="text/event-stream")

    def stream():
        final: dict = {}
        try:
            for event in graph.stream(
                {"question": question, "revisions": 0, "activity": []},
                config={"recursion_limit": 50},
                stream_mode="updates",
            ):
                for node, update in event.items():
                    yield _sse("stage", {
                        "node": node,
                        "label": STAGE_LABELS.get(node, node),
                        "activity": update.get("activity", []),
                    })
                    final.update(update)

            report = final.get("report")
            if report is not None:
                yield _sse("report", {
                    "report": report.model_dump(),
                    "markdown": to_markdown(report),
                })
            else:
                yield _sse("error", {"message": "No report produced."})
        except Exception as exc:  # noqa: BLE001 - surface any failure to the UI
            yield _sse("error", {"message": str(exc)})
        yield _sse("done", {})

    return Response(stream(), mimetype="text/event-stream")


if __name__ == "__main__":
    # threaded=True so the SSE stream doesn't block other requests.
    app.run(host="127.0.0.1", port=5001, threaded=True, debug=False)
