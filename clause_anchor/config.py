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

# --- LLM settings (wired now, used in Phase 2) ---
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
