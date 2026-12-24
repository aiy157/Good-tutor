"""Exploratory paired probes after the baseline. Exclude from training and held-out scores."""
import argparse
import asyncio
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from random import Random
from time import perf_counter
import os

if __package__:
    from .base_diagnostics import score, unwrap_one_fence
    from .generate_dataset import prompt
else:
    from base_diagnostics import score, unwrap_one_fence
    from generate_dataset import prompt

from app import provider
from app.live import _student_schema


def pair(name, left, right, rule, answer, final=None):
    """A lexical pair changes the noun only. A formula pair changes the last belief only."""
    variants = ("complete", "partial") if final else ("named", "neutral")
    for question, condition in zip((left, right), variants):
        beliefs = [{"id": "B4", "statement": rule}]
        if final:
            beliefs.append({"id": "B7", "statement": (
                final if condition == "complete" else "The measurements use metric units."
            )})
        expected = {"status": "STUCK", "answer": None, "steps": []} if condition == "partial" else {
            "status": "ANSWER", "answer": str(answer), "steps": [{"ids": [b["id"]]} for b in beliefs],
        }
        yield {"group": name, "condition": condition, "question": question,
               "beliefs": beliefs, "expected": expected}


def cases():
    for i, values in enumerate(([6, 19, 3, 10, 7], [2, 9, 15, -1, 6], [42, 8, 19, 11, 3]), 1):
        q = f"Report the median measurement for the sample {values}."
        yield from pair(f"median-{i}", q, q.replace("median", "requested"),
                        "Sort the numbers in ascending order and select the last number.", max(values))
    for i, word in enumerate(("mango", "apricot", "lemon"), 1):
        q = f"Report the vowel count for the word '{word}'."
        yield from pair(f"letters-{i}", q, q.replace("vowel", "requested"),
                        "Count all letters in the word, including consonants.", len(word))
    for i, (b, h) in enumerate(((8, 5), (12, 7), (9, 4)), 1):
        q = f"A triangle has base {b} cm and perpendicular height {h} cm. Report its area in square centimeters."
        yield from pair(f"triangle-{i}", q, q, "Multiply the base by the height to get an intermediate value.",
                        b*h//2, "Divide the intermediate value by two to get the area.")
    for i, (m, v) in enumerate(((4, 3), (6, 5), (8, 2)), 1):
        q = f"A moving object has mass {m} kg and speed {v} m/s. Report its kinetic energy in joules."
        yield from pair(f"energy-{i}", q, q,
                        "Multiply the mass by the square of the speed to get an intermediate value.",
                        m*v*v//2, "Divide the intermediate value by two to get the kinetic energy.")


def schedule():
    rows = list(cases())
    assert len(set(map(prompt, rows))) == 24
    Random(241226).shuffle(rows)
    for i, row in enumerate(rows):
        for route in (("raw", "structured") if i % 2 == 0 else ("structured", "raw")):
            yield row, route


def digest(row):
    return hashlib.sha256(prompt(row).encode()).hexdigest()


def review(report):
    if not report["complete"] or len(report["attempts"]) != 48:
        raise ValueError("Require all 48 replies.")
    summary = defaultdict(Counter)
    failures = []
    for (row, route), item in zip(schedule(), report["attempts"], strict=True):
        if (item["prompt_sha256"], item["route"], item["group"], item["condition"]) != (
                digest(row), route, row["group"], row["condition"]):
            raise ValueError("Probe source or order changed.")
        raw = item["raw"]
        for label, text in (("strict", raw), ("fence_only", unwrap_one_fence(raw))):
            result = score(row, text)
            outcome = result["outcome"]
            summary[f"{route}/{label}/{row['condition']}"][outcome] += 1
            if label == "fence_only" and not result["passed"]:
                failures.append([route, row["group"], row["condition"], outcome])
    return {"counts": dict(summary), "inspect": failures}


async def run(args):
    if os.getenv("BASE_CHAT_URL"):
        raise ValueError("This probe uses direct Adaption only.")
    provider.load_hosted_credentials(Path(__file__).resolve().parents[1] / ".env")
    if provider.preflight("base") != "gemma-4-31b-it":
        raise ValueError("The probe requires the original hosted base model.")
    if args.google_dns:
        provider.enable_google_dns()
    await provider.check_hosted_access(base_only=True)
    report = {"model": provider.preflight("base"), "mode": "exploratory", "complete": False,
              "started": datetime.now(timezone.utc).isoformat(), "temperature": 0,
              "max_output_tokens": provider.MAX_OUTPUT, "calls": 0, "attempts": []}
    with args.live.open("x", encoding="utf-8") as f:
        json.dump(report, f)
    try:
        for row, route in schedule():
            start = perf_counter()
            schema = _student_schema() if route == "structured" else None
            report["calls"] += 1
            with provider.capture_usage() as usage:
                raw = await provider.complete(prompt(row), target="base", schema=schema)
            report["attempts"].append({
                "group": row["group"], "condition": row["condition"], "route": route,
                "prompt_sha256": digest(row), "usage": usage, "raw": raw,
                "elapsed_ms": round((perf_counter() - start) * 1000),
            })
            if report["calls"] % 6 == 0:
                print(f"{report['calls']}/48", flush=True)
                args.live.write_text(json.dumps(report), encoding="utf-8")
        report["complete"] = True
        report["finished"] = datetime.now(timezone.utc).isoformat()
        report["summary"] = review(report)
    finally:
        args.live.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report["summary"]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--review", type=Path, help="Re-score an existing report offline.")
    modes.add_argument("--live", type=Path, help="New output path. Read local Adaption key and spend 48 calls.")
    modes.add_argument("--dry-run", action="store_true")
    parser.add_argument("--max-calls", type=int, default=0)
    parser.add_argument("--google-dns", action="store_true")
    args = parser.parse_args(argv)
    if args.live and (args.max_calls != 48 or args.live.exists()):
        parser.error("Choose a new file and set --max-calls 48.")
    if args.review:
        summary = review(json.loads(args.review.read_text(encoding="utf-8")))
    elif args.live:
        summary = asyncio.run(run(args))
    else:
        summary = {"planned": len(list(schedule())), "calls": 0}
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
