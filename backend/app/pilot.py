"""Explicit synthetic smoke test against the exact FastAPI routes used by the web UI."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path

import httpx

from . import provider
from .main import app


async def _exercise(report: dict) -> None:
    teaching = {"topic": "average", "text": "Add both class averages, then divide by two."}
    notes = {"text": "A triangle has four sides.", "passage": "A triangle has three sides."}
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://lesson.test",
        headers={"X-Lesson-Mode": "live_adaption"}, trust_env=False,
    ) as client:
        async def post(path: str, payload: dict) -> dict:
            response = await client.post("/api/" + path, json=payload)
            report["routes"][path] = response.status_code
            if response.status_code != 200:
                raise provider.ProviderError(f"Pilot stopped at {path} (HTTP {response.status_code}).")
            return response.json()

        preview = await post("interpret", teaching)
        if (preview["rule"] != "equal" or not preview.get("proof")
                or "divide by two" not in preview["beliefs"][1]["quote"]):
            raise provider.ProviderError("Extractor did not locate the taught division.")
        report["checks"]["extractor"] = True
        exam = await post("exam", {**teaching, "rule": preview["rule"], "proof": preview["proof"]})
        if (exam["diagnosis"] != "misconception" or exam["blamedId"] != "B2"
                or [(c["answer"], c["expected"]) for c in exam["cases"]] != [("70", "70"), ("70", "65")]):
            raise provider.ProviderError("Unexpected Student or Grader result.")
        report["checks"]["paired_cases_and_blame"] = True
        review = await post("notes/review", notes)
        if (review["verdict"] != "CONTRADICTED" or "four" not in review["learner_quote"]
                or "three" not in review["source_quote"]):
            raise provider.ProviderError("Notes review failed the contradiction check.")
        report["checks"]["notes_contradiction"] = True


async def run_smoke(directory: Path) -> Path:
    """Reserve a new file before billing. A partial run cannot be reported as a pass."""
    if provider.web_mode() != "live_adaption" or os.getenv("ADAPTION_FINETUNED_MODEL_ID", "").strip():
        raise provider.ProviderError("The synthetic pilot requires a direct Adaption base for all roles.")
    if int(os.getenv("LIVE_MAX_CALLS", "60")) < 5 or int(os.getenv("LIVE_REQUESTS_PER_MINUTE", "8")) < 3:
        raise provider.ProviderError("Pilot needs a budget of five calls and three web requests.")
    now = datetime.now(timezone.utc)
    directory.mkdir(parents=True, exist_ok=True)
    output = directory / f"adaption-smoke-{now:%Y%m%dT%H%M%S%fZ}.json"
    with output.open("x", encoding="utf-8") as file, provider.pilot_calls() as calls:
        report = {
            "test": "synthetic-web-smoke-v1", "utc": now.isoformat(),
            "model": provider.preflight("base"), "complete": False,
            "routes": {}, "checks": {}, "attempts": calls,
        }
        try:
            await _exercise(report)
            if ([call["target"] for call in calls] != ["base", "student", "student", "base", "base"]
                    or not all(call["valid_envelope"] for call in calls)):
                raise provider.ProviderError("Unexpected pilot inference sequence.")
            report["complete"] = True
        finally:
            json.dump(report, file, indent=2, allow_nan=False)
            print(f"Pilot attempts: {len(calls)}/5. Report: {output}")
    return output
