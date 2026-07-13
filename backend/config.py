"""Central configuration + secret loading.

Loads environment variables from ``backend/.env`` (git-ignored) exactly once,
early, before any agent reads ``ANTHROPIC_API_KEY``. Import this module at the
top of any entry point (``main.py``, ``data/seed.py``) so secrets are available.

Never log or print the actual key — only ``has_anthropic_key()`` /
``masked_key()`` are exposed for diagnostics.
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent
ENV_PATH = BACKEND_DIR / ".env"

# override=False → real shell env vars win over the file, which is the safe
# default for deployment (secrets injected by the platform take precedence).
load_dotenv(dotenv_path=ENV_PATH, override=False)


def has_anthropic_key() -> bool:
    """True if an Anthropic API key is configured (without revealing it)."""
    return bool(os.environ.get("ANTHROPIC_API_KEY", "").strip())


def masked_key() -> str:
    """A safe, non-secret preview for logs: ``sk-ant-…<last4>`` or ``(absent)``."""
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not key:
        return "(absent — template fallback in effect)"
    return f"sk-ant-…{key[-4:]} (len {len(key)})"
