"""The tools AURA can call.

Each tool is a plain Python function wrapped with @tool. The function's
NAME, type hints, and docstring are what the model reads to decide when to
call it — so the docstrings here are written for Gemini, not just for humans.

The model never runs this code itself. It *requests* a call; the agent loop
executes the function and feeds the result back to the model.
"""

from __future__ import annotations

import ast
import operator

from langchain_core.tools import tool

# ---------------------------------------------------------------------------
# Tool 1: Calculator (safe arithmetic — no eval())
# ---------------------------------------------------------------------------

# Using Python's built-in eval() on model output is a code-execution risk.
# Instead we parse the expression into an AST and only allow arithmetic nodes.
_ALLOWED_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
    ast.FloorDiv: operator.floordiv,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


# No eval() is not the same as safe: "9**9**9**9" is pure arithmetic and would
# still pin the CPU and exhaust memory computing a number with billions of digits.
# The expression comes from model output, which can be steered by text in web
# results, so its cost is bounded too.
_MAX_EXPRESSION_CHARS = 200
_MAX_EXPONENT = 1000
_MAX_MAGNITUDE = 10**300


def _check_magnitude(value: float) -> float:
    if isinstance(value, int) and not isinstance(value, bool) and abs(value) > _MAX_MAGNITUDE:
        raise ValueError("Result is too large.")
    return value


def _safe_eval(node: ast.AST) -> float:
    if isinstance(node, ast.Constant):  # a number literal
        if isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return _check_magnitude(node.value)
        raise ValueError("Only numeric literals are allowed.")
    if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_OPERATORS:
        left, right = _safe_eval(node.left), _safe_eval(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > _MAX_EXPONENT:
            raise ValueError(f"Exponent larger than {_MAX_EXPONENT} is not allowed.")
        return _check_magnitude(_ALLOWED_OPERATORS[type(node.op)](left, right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED_OPERATORS:
        return _ALLOWED_OPERATORS[type(node.op)](_safe_eval(node.operand))
    raise ValueError("Unsupported or unsafe expression.")


@tool
def calculator(expression: str) -> str:
    """Evaluate an arithmetic expression and return the numeric result.

    Use this for ANY math instead of computing it yourself, so numbers are
    exact. Supports + - * / ** % // and parentheses.
    Example input: "2900 * 0.08"  ->  "232.0"
    """
    if len(expression) > _MAX_EXPRESSION_CHARS:
        return f"ERROR: expression longer than {_MAX_EXPRESSION_CHARS} characters."
    try:
        tree = ast.parse(expression, mode="eval")
        return str(_safe_eval(tree.body))
    except Exception as exc:  # noqa: BLE001 - report any failure back to the model
        return f"ERROR: could not evaluate '{expression}' ({exc})."


# ---------------------------------------------------------------------------
# Tool 2: Web search (DuckDuckGo — free, no API key)
# ---------------------------------------------------------------------------


@tool
def web_search(query: str) -> str:
    """Search the live web for recent facts, statistics, news, or events.

    Use this when the answer depends on current or real-world data you don't
    already know (e.g. "India renewable energy capacity 2025"). Returns the
    top result snippets with their source URLs.
    """
    try:
        from ddgs import DDGS
    except ImportError:
        return "ERROR: web search unavailable (install the 'ddgs' package)."

    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=5))
    except Exception as exc:  # noqa: BLE001
        return f"ERROR: web search failed ({exc})."

    if not results:
        return f"No web results found for '{query}'."

    lines = []
    for r in results:
        title = r.get("title", "").strip()
        body = r.get("body", "").strip()
        href = r.get("href", "").strip()
        lines.append(f"- {title}: {body} (source: {href})")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Tool 3: Wikipedia lookup (encyclopedic background, no API key)
# ---------------------------------------------------------------------------


@tool
def wikipedia_lookup(topic: str) -> str:
    """Look up a concept, place, organization, or person on Wikipedia.

    Use this for stable background/definitions rather than breaking news.
    Returns a short summary of the best-matching article.
    """
    try:
        import wikipedia
    except ImportError:
        return "ERROR: wikipedia lookup unavailable (install 'wikipedia')."

    try:
        return wikipedia.summary(topic, sentences=5, auto_suggest=True)
    except wikipedia.DisambiguationError as exc:
        options = ", ".join(exc.options[:5])
        return f"'{topic}' is ambiguous. Try one of: {options}."
    except wikipedia.PageError:
        return f"No Wikipedia page found for '{topic}'."
    except Exception as exc:  # noqa: BLE001
        return f"ERROR: wikipedia lookup failed ({exc})."


# The RAG retriever lives in its own module (rag.py) but plugs in as just
# another tool — this is the whole payoff of the tool architecture.
from .rag import search_documents  # noqa: E402

# The list the agent binds to the model. Add new tools here.
ALL_TOOLS = [calculator, web_search, wikipedia_lookup, search_documents]
