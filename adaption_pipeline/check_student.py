"""Small, in-domain Student smoke test. Never reads course files or held-out data."""
import argparse
import asyncio
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.live import StudentReply, student_prompt
from app.provider import ADAPTION_URL, complete, preflight
from app.teaching import OPERATIONS
from app.verifier import LESSONS

QUESTION = LESSONS["average"][1].prompt
CASES = (
    ("valid", OPERATIONS["weighted"], "65"),
    ("counterfactual", OPERATIONS["equal"], "70"),
    ("missing", (OPERATIONS["equal"][0], "Record the class names in alphabetical order."), None),
)


def check(raw: str, answer: str | None) -> str:
    try:
        reply = StudentReply.model_validate_json(raw)
    except ValueError:
        return "invalid_schema"
    if reply.answer != answer:
        return "unexpected_answer"
    if answer is not None:
        ids = []
        for step in reply.steps:
            if len(step.ids) != 1:
                return "unsupported_citation"
            if not ids or ids[-1] != step.ids[0]:
                ids.extend(step.ids)
        if ids != ["B1", "B2"]:
            return "unsupported_citation"
    return "pass"


async def run(args):
    import os
    if args.adaption:
        if os.getenv("BASE_CHAT_URL") or args.max_calls != 3:
            raise ValueError("Use direct Adaption inference with --max-calls 3.")
        model = preflight("base")
        source = ADAPTION_URL
    else:
        source = f"http://127.0.0.1:{args.port}/api/chat"
        model = "qwen3:8b"
    report = {"source": source, "model": model, "started": datetime.now(timezone.utc).isoformat(),
              "question": QUESTION, "attempts": [], "complete": False, "calls": 0}
    if args.out:
        with args.out.open("x", encoding="utf-8") as f:
            json.dump(report, f)
    try:
        for kind, rules, expected in CASES:
            beliefs = [{"id": f"B{i}", "statement": rule} for i, rule in enumerate(rules, 1)]
            prompt = student_prompt(QUESTION, beliefs)
            report["calls"] += 1
            if args.adaption:
                raw = await complete(prompt)
            else:
                async with httpx.AsyncClient(trust_env=False, timeout=390) as client:
                    response = await client.post(source, json={
                        "model": model, "messages": [{"role": "user", "content": prompt}],
                        "think": False, "stream": False, "keep_alive": "30s",
                        "options": {"temperature": 0, "num_predict": 512},
                    })
                    response.raise_for_status()
                    body = response.json()
                    if body.get("model") != model or body.get("done_reason") != "stop":
                        raise ValueError("Unexpected or incomplete local response.")
                    raw = body["message"]["content"]
            outcome = check(raw, expected)
            report["attempts"].append({
                "kind": kind, "beliefs": beliefs, "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
                "prompt": prompt,
                "expected": expected, "reply": raw, "result": outcome,
            })
            print(model, kind, outcome, flush=True)
        report["complete"] = True
    finally:
        if args.out:
            args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return int(any(x["result"] != "pass" for x in report["attempts"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--ollama", action="store_true", help="Local Qwen3 8B, already installed.")
    mode.add_argument("--adaption", action="store_true", help="Billable base inference with --max-calls 3.")
    parser.add_argument("--max-calls", type=int, default=0)
    parser.add_argument("--port", type=int, default=11434)
    parser.add_argument("--out", type=Path, help="Write a new JSON report with synthetic prompts and replies.")
    try:
        raise SystemExit(asyncio.run(run(parser.parse_args())))
    except (ValueError, OSError, httpx.HTTPError) as error:
        parser.error(str(error) or type(error).__name__)
