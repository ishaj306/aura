"""Configuration and secrets loading.

We read the Gemini API key from a `.env` file. The user's key is stored
under the name `google-gemini-api`, but `langchain-google-genai` looks for
the environment variable `GOOGLE_API_KEY`, so we bridge the two here.
"""

from __future__ import annotations

import os

from dotenv import find_dotenv, load_dotenv

# The Gemini model AURA runs on. `*-latest` aliases always resolve to a current
# model that supports tool/function calling (the agent depends on it), so this
# won't break when a specific version is retired.
#
# We default to flash-LITE: each research run makes several model calls, and the
# full `gemini-flash-latest` free tier is only ~20 requests/DAY — enough for ~3
# runs before a 429. Flash-lite has a much larger free-tier quota. Set
# AURA_MODEL=gemini-flash-latest (with billing enabled) for higher-quality runs.
MODEL_NAME = os.getenv("AURA_MODEL", "gemini-flash-lite-latest")

# Temperature 0.2: we want analytical, repeatable answers, not creativity.
TEMPERATURE = float(os.getenv("AURA_TEMPERATURE", "0.2"))

# Safety valve so a confused agent can't loop forever calling tools.
MAX_AGENT_STEPS = int(os.getenv("AURA_MAX_STEPS", "12"))

# How many times the Critic may send the report back to the Analyst before we
# accept it. 1 keeps the self-correction loop meaningful without burning quota.
MAX_REVISIONS = int(os.getenv("AURA_MAX_REVISIONS", "1"))


def load_api_key() -> str:
    """Load the Gemini key from .env and expose it as GOOGLE_API_KEY.

    Returns the key so callers can fail loudly if it's missing.
    """
    # find_dotenv walks up the directory tree, so this works whether you run
    # from the repo root or from inside research_agent/.
    load_dotenv(find_dotenv())

    key = os.getenv("google-gemini-api") or os.getenv("GOOGLE_API_KEY")
    if not key:
        raise RuntimeError(
            "No Gemini API key found. Add `google-gemini-api=YOUR_KEY` to a "
            ".env file at the project root (see .env.example)."
        )

    # langchain-google-genai reads this exact variable name.
    os.environ["GOOGLE_API_KEY"] = key
    return key
