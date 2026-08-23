"""
Configuration: central place for settings and environment variables.

Keeps all configurable values in one place so they're easy to find and
change — no magic numbers buried in logic.
"""

import os
from pathlib import Path


# --- Paths ---
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
POLICY_MANUAL_PATH = DATA_DIR / "policy-manual.md"

# --- Retrieval settings ---
TOP_N_RESULTS = 5  # how many candidate clauses the retriever returns

# --- LLM settings ---
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
PRIMARY_MODEL = "gemini-3.6-flash"
FALLBACK_MODELS = [
    "gemini-3.6-flash",
    "gemini-2.5-flash",
    "gemini-2.0-flash",
    "gemini-1.5-flash",
]


def call_gemini_with_fallback(client, contents, config, preferred_model: str = PRIMARY_MODEL):
    """
    Attempts to generate content using preferred_model first.
    If 503 Service Unavailable, 429 Rate Limit, or Model Not Found errors occur,
    automatically cascades to fallback models:
    [gemini-3.6-flash -> gemini-2.5-flash -> gemini-2.0-flash -> gemini-1.5-flash].
    """
    import time

    candidates = [preferred_model] + [m for m in FALLBACK_MODELS if m != preferred_model]

    last_exception = None
    for model in candidates:
        for attempt in range(2):  # retry up to 2 times per model for transient 503 spikes
            try:
                response = client.models.generate_content(
                    model=model,
                    contents=contents,
                    config=config,
                )
                return response
            except Exception as e:
                last_exception = e
                time.sleep(1)

    if last_exception:
        raise last_exception
