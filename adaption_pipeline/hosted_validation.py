"""Run the bilingual validation sample on an explicitly selected Adaption hosted model."""

import argparse
import asyncio
from hashlib import sha256
import json
import os
from pathlib import Path
from statistics import median

if __package__:
    from . import prompt_ab as journal
    from .compare_models import metrics, plan, prompt, score
else:
    import prompt_ab as journal
    from compare_models import metrics, plan, prompt, score

from app import provider
from app.live import _student_schema


def prepare(model):
    if not model or model != model.strip() or model.lower().startswith(("stack:", "stack/")):
        raise ValueError("Specify an exact hosted model ID.")
    rows = plan(20, "validation")
    jobs = []
    for n, row in enumerate(rows, 1):
        text = prompt(row)
        if json.loads(text.rsplit("\n", 1)[1]) != {k: row[k] for k in ("question", "beliefs")}:
            raise ValueError("Unexpected Student input.")
        jobs.append(({
            "call": n, "group": row["group"], "kind": row["kind"], "route": "structured",
            "prompt_sha256": sha256(text.encode()).hexdigest(),
        }, text))
    header = {
        "experiment": "filo-hosted-validation-v1", "model": model, "temperature": 0,
        "max_output_tokens": provider.MAX_OUTPUT, "planned_calls": len(jobs),
        "cases_sha256": journal.digest(rows), "schedule_sha256": journal.digest([key for key, _ in jobs]),
        "schema_sha256": journal.digest(provider._chat_schema(_student_schema())),
    }
    return rows, jobs, header


def review(path, rows, jobs, header):
    saved, used = journal.load(path, jobs, header, single_attempt=True)
    if len(saved) != len(jobs):
        raise ValueError("Incomplete hosted validation. Inspect --status before resuming.")
    scored = [
        {**{k: row[k] for k in ("group", "kind", "family", "language")},
         **score(row, saved[i].get("raw", ""))}
        for i, row in enumerate(rows, 1)
    ]
    replies = [item for item in saved.values() if "raw" in item]
    return {
        **header, "journal_sha256": sha256(path.read_bytes()).hexdigest(),
        "attempts": used, "replies": len(replies), "metrics": metrics(scored),
        "unusable_calls": sorted(i for i, item in saved.items() if journal.unusable(item)),
        "by_language": {lang: metrics([r for r in scored if r["language"] == lang])
                        for lang in ("en", "th")},
        "failed_cases": [r for r in scored if not r["passed"]],
        "median_latency_ms": median(item["elapsed_ms"] for item in saved.values()),
        "reported_usage_for_replies": {field: sum(item["usage"][field] for item in replies)
                  for field in ("input_tokens", "output_tokens", "total_tokens", "cost_usd")
                  if replies and all(field in item.get("usage", {}) for item in replies)},
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="Hosted model ID selected for this run.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--live", type=Path, help="New journal. Uses Adaption credits.")
    mode.add_argument("--resume", type=Path)
    mode.add_argument("--review", type=Path)
    mode.add_argument("--status", type=Path)
    parser.add_argument("--max-calls", type=int, default=0, help="Total attempts including failures.")
    parser.add_argument("--google-dns", action="store_true")
    parser.add_argument("--out", type=Path, help="New report file for --review.")
    args = parser.parse_args(argv)
    if args.out and not args.review:
        parser.error("--out requires --review.")
    rows, jobs, header = prepare(args.model)
    if args.dry_run:
        result = {**header, "calls": 0}
    elif args.status:
        saved, used = journal.load(args.status, jobs, header, single_attempt=True)
        result = {"attempts": used, "scored_slots": len(saved), "missing": len(jobs) - len(saved),
                  "unusable": sum(journal.unusable(item) for item in saved.values()),
                  "minimum_total_cap_if_stopped": used + len(jobs) - len(saved)}
    elif args.review:
        result = review(args.review, rows, jobs, header)
    else:
        if args.google_dns:
            provider.enable_google_dns()
        original = os.environ.get("ADAPTION_BASE_MODEL")
        os.environ["ADAPTION_BASE_MODEL"] = args.model
        try:
            asyncio.run(journal.run(args.live or args.resume, jobs, header,
                                    bool(args.resume), args.max_calls, rpm=24, single_attempt=True))
        finally:
            if original is None:
                os.environ.pop("ADAPTION_BASE_MODEL", None)
            else:
                os.environ["ADAPTION_BASE_MODEL"] = original
        return
    if args.out:
        with args.out.open("x", encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
    else:
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
