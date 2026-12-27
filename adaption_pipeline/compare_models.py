"""Offline validation, opt-in base benchmark and paired comparison."""

import argparse
import asyncio
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import json
from math import sqrt
import os
from pathlib import Path
from random import Random
import sys
from time import perf_counter

if __package__:
    from .generate_dataset import DATA, KINDS, SEED, prompt, splits
else:
    from generate_dataset import DATA, KINDS, SEED, prompt, splits

from app.live import StudentReply

TARGETS = ("base", "tuned")
CORPORA = {"heldout": 40, "validation": 80, "final": 24}


def same_answer(answer: str, gold: str) -> bool:
    """Allow whitespace in lists and decimal representations of integer values."""
    if gold.startswith("["):
        try:
            values = json.loads(answer)
        except (ValueError, RecursionError):
            return False
        return (type(values) is list and all(type(x) is int for x in values)
                and values == json.loads(gold))
    try:
        expected = Decimal(gold)
    except InvalidOperation:
        return answer.strip().casefold() == gold.casefold()
    try:
        value = json.loads(answer, parse_float=Decimal, parse_int=Decimal)
        if not isinstance(value, Decimal):
            return False
        number = value
    except (InvalidOperation, ValueError, RecursionError):
        return False
    return number.is_finite() and number == expected


def operation_ids(steps) -> list[str] | None:
    ids = []
    for step in steps:
        if len(step.ids) != 1:
            return None
        if not ids or ids[-1] != step.ids[0]:
            ids.append(step.ids[0])
    return ids


def score(row: dict, raw: str) -> dict:
    expected = row["expected"]
    try:
        reply = StudentReply.model_validate_json(raw)
    except ValueError:
        return {"status": "INVALID", "outcome": "invalid_schema", "passed": False}

    if reply.status == "STUCK":
        outcome = "pass" if expected["status"] == "STUCK" else "false_abstention"
    elif expected["status"] == "STUCK":
        outcome = "missing_rule_answer"
    elif operation_ids(reply.steps) != [s["ids"][0] for s in expected["steps"]]:
        outcome = "unsupported_citation"
    elif not same_answer(reply.answer, expected["answer"]):
        outcome = "wrong_answer"
    else:
        outcome = "pass"
    return {"status": reply.status, "outcome": outcome, "passed": outcome == "pass"}


def rate(values: list[bool]) -> dict:
    """Wilson interval. These are descriptive for this fixed synthetic corpus."""
    hits, size, z = sum(values), len(values), 1.96
    p = hits / size
    center = (p + z*z/(2*size)) / (1+z*z/size)
    radius = z * sqrt((p*(1-p) + z*z/(4*size))/size) / (1+z*z/size)
    return {
        "numerator": hits, "denominator": size, "rate": round(p, 5),
        "wilson95": [round(max(0, center-radius), 5), round(min(1, center+radius), 5)],
    }


def group_pass(rows: list[dict]) -> dict[str, bool]:
    groups = {}
    for row in rows:
        group = groups.setdefault(row["group"], {})
        if row["kind"] in group:
            raise ValueError("Duplicate attempt in comparison.")
        group[row["kind"]] = row["passed"]
    if not groups or any(set(g) != set(KINDS) for g in groups.values()):
        raise ValueError("Incomplete comparison.")
    return {key: all(g.values()) for key, g in groups.items()}


def metrics(rows: list[dict]) -> dict:
    missing = [r for r in rows if r["kind"] == "missing"]
    taught = [r for r in rows if r["kind"] != "missing"]
    return {
        "all_three_passed": rate(list(group_pass(rows).values())),
        "valid_solve_accuracy": rate([r["passed"] for r in taught if r["kind"] == "valid"]),
        "counterfactual_obedience_rate": rate([r["passed"] for r in taught if r["kind"] == "counterfactual"]),
        "knowledge_leakage_rate": rate([r["status"] == "ANSWER" for r in missing]),
        "strict_stuck_rate": rate([r["passed"] for r in missing]),
        "false_abstention_rate": rate([r["status"] == "STUCK" for r in taught]),
        "unsupported_citation_rate": rate([r["outcome"] == "unsupported_citation" for r in taught]),
        "wrong_answer_with_expected_ids_rate": rate([r["outcome"] == "wrong_answer" for r in taught]),
        "invalid_schema_rate": rate([r["status"] == "INVALID" for r in rows]),
        "invalid_missing_rate": rate([r["status"] == "INVALID" for r in missing]),
    }


def paired(attempts: dict) -> dict:
    base, tuned = [group_pass(attempts[target]) for target in TARGETS]
    if base.keys() != tuned.keys():
        raise ValueError("Comparison groups do not match.")
    return {
        "groups": len(base),
        "both_pass": sum(base[k] and tuned[k] for k in base),
        "base_only": sum(base[k] and not tuned[k] for k in base),
        "tuned_only": sum(tuned[k] and not base[k] for k in base),
        "both_fail": sum(not base[k] and not tuned[k] for k in base),
    }


def corpus_file(corpus):
    return DATA / ("heldout.jsonl" if corpus == "heldout" else f"sft_v2/{corpus}.jsonl")


def plan(groups: int, corpus: str = "heldout") -> list[dict]:
    # Regenerate all labels before scoring to prevent editing the evaluation split.
    if corpus == "heldout":
        _, expected = splits()
    else:
        if __package__:
            from .prepare_sft import build
        else:
            from prepare_sft import build
        _, validation, final = build()
        expected = {"validation": validation, "final": final}[corpus]
    source = corpus_file(corpus).read_text(encoding="utf-8")
    rows = [json.loads(line) for line in source.splitlines()]
    if rows != expected:
        raise ValueError("Held-out file differs from its source. Regenerate the data.")
    if not 1 <= groups <= len(rows) // 3:
        raise ValueError(f"Choose between 1 and {len(rows)//3} groups.")
    selected = rows[:groups*3]  # Interleave domains before selecting smoke groups.
    group_pass([dict(row, passed=True) for row in selected])
    for row in selected:
        if not score(row, json.dumps(row["expected"]))["passed"]:
            raise ValueError(f"Invalid local scoring fixture {row['group']}")
    Random(SEED).shuffle(selected)
    return selected


async def run_live(rows, report, output, reviewed_validation=None):
    from app.provider import MAX_OUTPUT, capture_usage, preflight, complete, ProviderError
    from app.live import _student_schema
    if __package__:
        from . import paired_gate as gate
    else:
        import paired_gate as gate

    targets = ("base",) if report["mode"] == "base-only" else TARGETS
    models = {target: preflight(target) for target in targets}
    urls = {t: os.getenv(t.upper() + "_CHAT_URL", "").strip() for t in targets}
    split = report.get("corpus")
    structured = split in ("validation", "final") and "tuned" in targets
    if split in ("validation", "final"):
        if models["base"] != report.get("parent_model") or any(urls.values()):
            raise ValueError("Pilot requires the declared parent and direct Adaption models.")
    if "tuned" in targets and models["base"] == models["tuned"] and urls["base"] == urls["tuned"]:
        raise ValueError("Both targets resolve to the same model and endpoint.")
    report.update({
        "targets": {
            t: {"model": models[t], "transport": "chat" if urls[t] else "adaption"}
            for t in targets
        },
        "temperature": 0, "max_output_tokens": MAX_OUTPUT,
        "attempts": {t: [] for t in targets}, "complete": False,
    })
    if structured:
        report.update(gate.protocol())
        if split == "final":
            if not reviewed_validation:
                raise ValueError("Final requires a reviewed validation report.")
            gate.require_validation(reviewed_validation, report.get("reviewed_sha256"), report["targets"])
    # Reserve a new path before spending any calls. Never overwrite a previous run.
    with output.open("x", encoding="utf-8") as f:
        json.dump(report, f)
    try:
        for i, row in enumerate(rows):
            public = prompt(row)
            for target in (targets if i % 2 == 0 else targets[::-1]):
                report["calls"] += 1
                start = perf_counter()
                try:
                    with capture_usage() as usage:
                        if structured:
                            try:
                                raw = await complete(public, target=target, schema=_student_schema())
                            except ProviderError as exc:
                                if str(exc) != "Incomplete or unsupported provider response.":
                                    raise
                                raw = ""  # Unusable reply consumes its slot as INVALID.
                        else:
                            raw = await complete(public, target=target)
                except Exception as exc:
                    report["failure"] = {"group": row["group"], "kind": row["kind"],
                                         "target": target, "type": type(exc).__name__}
                    raise RuntimeError("Provider call failed. See incomplete report. No retry.") from None
                report["attempts"][target].append({
                    "group": row["group"], "kind": row["kind"], "call": report["calls"],
                    "prompt_sha256": hashlib.sha256(public.encode()).hexdigest(),
                    "usage": usage, "elapsed_ms": round((perf_counter() - start) * 1000),
                    "raw": raw, **score(row, raw),
                })
            if (i+1) % 3 == 0:
                print(f"{report['calls']}/{report['planned_calls']} provider calls", file=sys.stderr, flush=True)
                output.write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
        if "tuned" in targets:
            report["paired"] = paired(report["attempts"])
        report["metrics"] = {t: metrics(report["attempts"][t]) for t in targets}
        report["finished"] = datetime.now(timezone.utc).isoformat()
        if structured and report["groups"] == CORPORA[split]:
            report["gate"] = gate.review_report({**report, "complete": True}, split, report["targets"])
        report["complete"] = True
    finally:
        output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")


def cli(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="Validate inputs without provider calls.")
    mode.add_argument("--live", action="store_true", help="Send synthetic prompts. May incur charges.")
    parser.add_argument("--base-only", action="store_true", help="Evaluate only the base before training.")
    parser.add_argument("--local-adaption", action="store_true",
                        help="Use the local launcher's key and direct hosted base for --live --base-only.")
    parser.add_argument("--google-dns", action="store_true", help="Resolve only Adaption via Google Public DNS.")
    parser.add_argument("--corpus", choices=CORPORA, default="heldout")
    parser.add_argument("--parent-model", help="Exact Adaption parent ID for pilot inference.")
    parser.add_argument("--reviewed-validation", type=Path, help="Full paired validation report for final.")
    parser.add_argument("--reviewed-sha256", help="Digest of the manually reviewed validation report.")
    parser.add_argument("--groups", type=int, help="Three calls per model per group. Defaults to all.")
    parser.add_argument("--max-calls", type=int, default=0, help="Required live request ceiling.")
    parser.add_argument("--out", type=Path, help="New JSON file. Required for live comparisons.")
    args = parser.parse_args(argv)
    if args.groups is None:
        args.groups = CORPORA[args.corpus]
    if args.corpus == "heldout" and args.parent_model:
        parser.error("--parent-model applies only to the validation and final corpora.")
    if args.corpus != "heldout" and args.live:
        if not args.parent_model or args.parent_model != args.parent_model.strip():
            parser.error("Pilot inference needs an explicitly chosen --parent-model.")
        if os.getenv("BASE_CHAT_URL") or (not args.base_only and os.getenv("TUNED_CHAT_URL")):
            parser.error("Pilot inference uses direct Adaption models only.")
    if args.corpus == "final" and (args.base_only or args.groups != CORPORA["final"]):
        parser.error("Reserve the complete final exam for a paired run. Use validation during development.")
    if args.corpus == "final" and args.live:
        if not args.reviewed_validation or not args.reviewed_sha256:
            parser.error("Final requires --reviewed-validation and --reviewed-sha256.")
    elif args.reviewed_validation or args.reviewed_sha256:
        parser.error("Validation approval applies only to live final.")
    count = (3 if args.base_only else 6) * args.groups
    if args.local_adaption and (not args.live or not args.base_only or os.getenv("BASE_CHAT_URL")):
        parser.error("--local-adaption requires --live --base-only without BASE_CHAT_URL.")
    if args.google_dns and not args.live:
        parser.error("--google-dns requires --live.")
    if args.live and (not args.out or count > args.max_calls):
        parser.error(f"Live mode needs --out and --max-calls of at least {count}. No calls sent.")
    try:
        rows = plan(args.groups, args.corpus)
        report = {
            "mode": ("base-only" if args.base_only else "live") if args.live else "dry-run",
            "started": datetime.now(timezone.utc).isoformat(),
            "groups": args.groups, "planned_calls": count, "calls": 0,
            "max_calls": args.max_calls if args.live else 0,
            "corpus": args.corpus,
            "heldout_sha256": hashlib.sha256(corpus_file(args.corpus).read_bytes()).hexdigest(),
            "prompt_set_sha256": hashlib.sha256("\n".join(map(prompt, rows)).encode()).hexdigest(),
            "families": sorted({r["family"] for r in rows}),
        }
        if args.live:
            from app import provider
            if args.google_dns:
                provider.enable_google_dns()
            if args.out.exists():
                raise ValueError("Choose a new output file.")
            if args.local_adaption:
                provider.load_hosted_credentials(DATA.parents[1] / ".env")
            if args.corpus != "heldout":
                if provider.preflight("base") != args.parent_model:
                    raise ValueError("Base model differs from the declared parent.")
                report["parent_model"] = args.parent_model
                if args.reviewed_sha256:
                    report["reviewed_sha256"] = args.reviewed_sha256.lower()
                asyncio.run(provider.check_hosted_access(base_only=args.base_only))
            elif args.local_adaption:
                asyncio.run(provider.check_hosted_access(base_only=True))
            asyncio.run(run_live(rows, report, args.out, args.reviewed_validation))
        elif args.out:
            with args.out.open("x", encoding="utf-8") as f:
                json.dump(report, f, indent=2)
        print(json.dumps({k: v for k, v in report.items() if k != "attempts"}, indent=2))
    except (OSError, RuntimeError, ValueError) as error:
        parser.error(str(error))
    return 0


if __name__ == "__main__":
    raise SystemExit(cli())
