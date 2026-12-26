"""Enable hosted inference on the production alias only, by explicit opt-in."""

import os

from backend.app.main import app

# Preview branches and unconfigured deployments must never spend model credits.
enabled = os.getenv("VERCEL_ENV") == "production" and os.getenv("BLANKSLATE_PUBLIC_LIVE") == "1"
os.environ.update(
    MOCK_MODE=str(not enabled), LOCAL_OLLAMA_MODE="false", LIVE_ADAPTION_MODE=str(enabled),
    ADAPTION_BASE_MODEL="gemma-4-31b-it", ADAPTION_FINETUNED_MODEL_ID="",
)
app.state.public_live = enabled

__all__ = ["app"]
