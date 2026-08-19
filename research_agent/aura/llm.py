"""Builds the Gemini chat model that powers AURA."""

from __future__ import annotations

from langchain_google_genai import ChatGoogleGenerativeAI

from .config import MODEL_NAME, TEMPERATURE, load_api_key


def get_llm(temperature: float | None = None) -> ChatGoogleGenerativeAI:
    """Return a configured Gemini chat model.

    This is the single place the rest of the app asks for a model, so if you
    ever swap models (e.g. gemini-2.0-flash -> gemini-2.5-pro) you change it
    here and nowhere else.
    """
    load_api_key()  # ensures GOOGLE_API_KEY is set before the client is built
    return ChatGoogleGenerativeAI(
        model=MODEL_NAME,
        temperature=TEMPERATURE if temperature is None else temperature,
        # Gemini occasionally returns transient 429/503s under load; retry with
        # backoff so a single spike doesn't kill a research run.
        max_retries=4,
    )
