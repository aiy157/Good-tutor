"""Re-score a completed base report offline and identify replies for manual review."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re

if __package__:
    from .compare_models import DATA, metrics, plan, prompt, same_answer, score
else:
    from compare_models import DATA, metrics, plan, prompt, same_answer, score

from app.live import StudentReply


def verify(report: dict, groups: int) -> list[tuple[dict, dict]]:
    """Rebuild the frozen inputs and check all reported scores against raw text."""
    rows = plan(groups)
    attempts = report["attempts"]["base"]
    if (report["mode"] != "base-only" or report["complete"] is not True or "failure" in report
            or any(set(report[key]) != {"base"} for key in ("attempts", "targets", "metrics"))
            or report["groups"] != groups or report["families"] != sorted({r["family"] for r in rows})
            or not (report["planned_calls"] == report["calls"] == len(attempts) == len(rows))
            or report["max_calls"] < len(rows)):
        raise ValueError("Expected a complete base-only report for the requested groups.")
    if (report["heldout_sha256"] != hashlib.sha256((DATA / "heldout.jsonl").read_bytes()).hexdigest()
            or report["prompt_set_sha256"] != hashlib.sha256("\n".join(map(prompt, rows)).encode()).hexdigest()):
        raise ValueError("Corpus or prompt set changed.")
    index = {(a["group"], a["kind"]): a for a in attempts}
    if len(index) != len(rows) or {a["call"] for a in attempts} != set(range(1, len(rows) + 1)):
        raise ValueError("Duplicate or incomplete attempts.")
    checked = []
    for row in rows:
        attempt = index.get((row["group"], row["kind"]))
        if not attempt or attempt["prompt_sha256"] != hashlib.sha256(prompt(row).encode()).hexdigest():
            raise ValueError("Missing or mismatched prompt.")
        if not isinstance(attempt["raw"], str) or any(
            attempt[k] != v for k, v in score(row, attempt["raw"]).items()
        ):
            raise ValueError("Saved score disagrees with raw reply.")
        checked.append((row, attempt))
    if metrics(attempts) != report["metrics"]["base"]:
        raise ValueError("Reported metrics disagree with recomputed scores.")
    return checked


def missing_condition(row: dict, valid: dict) -> str:
    if not row["beliefs"]:
        return "empty"
    used = {bid for step in valid["expected"]["steps"] for bid in step["ids"]}
    operations = {(b["id"], b["statement"]) for b in valid["beliefs"] if b["id"] in used}
    remaining = {(b["id"], b["statement"]) for b in row["beliefs"]}
    return "partial_operation" if operations & remaining else "distractors_only"


def apparent_answer(raw: str) -> bool:
    """Heuristic for manual review of invalid replies. Never repair or rescore them."""
    field = re.search(r'''["']answer["']\s*:\s*''', raw)
    if field:
        try:
            value, _ = json.JSONDecoder().raw_decode(raw[field.end():])
            return value is not None and (not isinstance(value, str) or bool(value.strip()))
        except (ValueError, RecursionError):
            pass
    return bool(re.search(r'''["']status["']\s*:\s*["']ANSWER["']''', raw))


def unwrap_one_fence(raw: str) -> str:
    """Secondary analysis only. No prose extraction, JSON repair or type coercion."""
    match = re.fullmatch(r"```(?:json)?[ \t]*\r?\n(.+?)\r?\n[ \t]*```", raw.strip(), re.DOTALL)
    return match[1] if match and "```" not in match[1] else raw


def breakdown(checked: list[tuple[dict, dict]]) -> dict:
    valid = {r["group"]: r for r, _ in checked if r["kind"] == "valid"}
    missing = dict(missing_answers=0, strict_stuck=0, invalid_missing=0, missing_matches_valid_answer=0)
    by_family = defaultdict(lambda: Counter(groups=0, valid_pass=0, counterfactual_pass=0,
                                            counterfactual_matches_valid_answer=0, invalid_total=0, **missing))
    by_condition = defaultdict(lambda: Counter(groups=0, **missing))
    flags = defaultdict(list)
    failures = []
    for row, attempt in checked:
        group, kind = row["group"], row["kind"]
        outcome, status = attempt["outcome"], attempt["status"]
        counts = by_family[row["family"]]
        counts["invalid_total"] += status == "INVALID"
        if kind == "missing":
            condition = by_condition[missing_condition(row, valid[group])]
            field = {"ANSWER": "missing_answers", "STUCK": "strict_stuck", "INVALID": "invalid_missing"}[status]
            for tally in (condition, counts):
                tally["groups"] += 1
                tally[field] += 1
        else:
            counts[kind + "_pass"] += attempt["passed"]
        if attempt["passed"]:
            continue
        case = group + "/" + kind
        failures.append({"case": case, "call": attempt["call"], "outcome": outcome})
        if status == "INVALID" and kind == "missing" and apparent_answer(attempt["raw"]):
            flags["invalid_missing_apparent_answer"].append(case)
        if status != "ANSWER":
            continue
        reply = StudentReply.model_validate_json(attempt["raw"])
        if kind != "valid" and same_answer(reply.answer, valid[group]["expected"]["answer"]):
            flag = kind + "_matches_valid_answer"
            flags[flag].append(case)
            counts[flag] += 1
            if kind == "missing":
                condition[flag] += 1
        cited = {bid for step in reply.steps for bid in step.ids}
        unknown = cited - {b["id"] for b in row["beliefs"]}
        if kind == "missing":
            flags["missing_unknown_id" if unknown else "missing_active_ids_only"].append(case)
        elif outcome == "unsupported_citation":
            if unknown:
                flags["taught_unknown_id"].append(case)
            elif any(len(step.ids) != 1 for step in reply.steps):
                flags["taught_multiple_ids"].append(case)
            else:
                flags["taught_wrong_sequence"].append(case)
    return {
        "metrics": metrics([a for _, a in checked]), "by_family": dict(by_family),
        "missing_by_condition": dict(by_condition), "flags": dict(flags),
        "failures": sorted(failures, key=lambda x: x["call"]),
    }


def diagnose(report: dict, groups: int = 40) -> dict:
    checked = verify(report, groups)
    secondary, unwrapped = [], []
    for row, attempt in checked:
        text = unwrap_one_fence(attempt["raw"])
        if text != attempt["raw"]:
            unwrapped.append(row["group"] + "/" + row["kind"])
        secondary.append((row, {**attempt, "raw": text, **score(row, text)}))
    return {
        "model": report["targets"]["base"]["model"], "groups": groups,
        "heldout_sha256": report["heldout_sha256"], "prompt_set_sha256": report["prompt_set_sha256"],
        **breakdown(checked),
        "fence_only": {"unwrapped_cases": sorted(unwrapped), **breakdown(secondary)},
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--groups", type=int, default=40, help="Require this many complete groups.")
    parser.add_argument("--out", type=Path, help="Write a new file instead of printing JSON.")
    args = parser.parse_args(argv)
    try:
        result = diagnose(json.loads(args.report.read_text(encoding="utf-8")), args.groups)
        if args.out:
            with args.out.open("x", encoding="utf-8") as f:
                json.dump(result, f, sort_keys=True, indent=2)
                f.write("\n")
        else:
            print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    except (ValueError, OSError, TypeError, KeyError, RecursionError) as exc:
        parser.error(f"Cannot verify base report ({type(exc).__name__}): {exc}")


if __name__ == "__main__":
    main()
