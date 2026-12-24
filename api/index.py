"""Vercel entry point for the public, credit-free lesson preview."""

import os

from backend.app.main import app

# Keep the public deployment independent of workstation or team environment defaults.
os.environ.update(MOCK_MODE="true", LOCAL_OLLAMA_MODE="false", LIVE_ADAPTION_MODE="false")

__all__ = ["app"]
