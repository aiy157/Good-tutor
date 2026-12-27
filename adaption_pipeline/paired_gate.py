"""Offline scoring of a complete, matched Base/LoRA Student run."""
from hashlib import sha256
import json

if __package__:
    from . import compare_models as benchmark
else:
    import compare_models as benchmark


WATCHED = ("missing_rule_answer", "false_abstention", "invalid_schema", "unsupported_citation")
FAILURES = (*WATCHED, "wrong_answer")
THAI_REVIEW = ("weighted_average", "merge_sort")


def protocol():
    from app.live import _student_schema
    from app.provider import MAX_OUTPUT, _chat_schema
    schema = json.dumps(_chat_schema(_student_schema()), sort_keys=True, ensure_ascii=False,
                        separators=(",", ":")).encode()
    return {"route": "structured", "temperature": 0, "max_output_tokens": MAX_OUTPUT,
            "schema_sha256": sha256(schema).hexdigest()}


def review_report(report, split, targets):
    """Rebuild every score from the original responses, ignoring stored metrics."""
    groups = benchmark.CORPORA[split]
    size = groups * len(benchmark.KINDS)
    expected = {
        **protocol(), "mode": "live", "corpus": split, "groups": groups,
        "parent_model": targets["base"]["model"], "targets": targets,
        "calls": 2 * size, "planned_calls": 2 * size,
        "heldout_sha256": sha256(benchmark.corpus_file(split).read_bytes()).hexdigest(),
    }
    if (split not in ("validation", "final") or report.get("complete") is not True
            or any(report.get(k) != v for k, v in expected.items())
            or set(targets) != set(benchmark.TARGETS)
            or any(t["transport"] != "adaption" for t in targets.values())
            or targets["base"]["model"] == targets["tuned"]["model"]):
        raise ValueError("Incomplete or mismatched Adaption comparison.")
    records = []
    for arm_index, arm in enumerate(benchmark.TARGETS):
        for i, attempt in enumerate(report["attempts"][arm]):
            if attempt["call"] != 2 * i + 1 + (arm_index ^ (i % 2)):
                raise ValueError("Unexpected paired call order.")
            records.append({"arm": arm, "slot": i + 1, "raw": attempt["raw"],
                            "prompt_sha256": attempt["prompt_sha256"]})
    result = summarize(records, split)
    if result["prompt_set_sha256"] != report.get("prompt_set_sha256"):
        raise ValueError("Prompt set changed.")
    return result


def require_validation(path, reviewed_sha256, targets):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != reviewed_sha256:
        raise ValueError("Review the complete validation report before opening final.")
    try:
        result = review_report(json.loads(raw), "validation", targets)
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError("Malformed validation report.") from exc
    if not result["passed"]:
        raise ValueError("Validation did not pass. Keep the final exam sealed.")


def _index(records, prompts):
    """Completion order may vary. Slot numbers always refer to the shuffled plan."""
    hashes = [sha256(text.encode("utf-8")).hexdigest() for text in prompts]
    indexed = {}
    for item in records:
        if not isinstance(item, dict):
            raise ValueError("Expected a paired response record.")
        slot, arm = item.get("slot"), item.get("arm")
        if type(slot) is not int or not 1 <= slot <= len(hashes) or arm not in benchmark.TARGETS:
            raise ValueError("Invalid slot or arm.")
        if (slot, arm) in indexed:
            raise ValueError(f"Duplicate {arm} response at slot {slot}.")
        if item.get("prompt_sha256") != hashes[slot - 1]:
            raise ValueError(f"Prompt mismatch for {arm} at slot {slot}.")
        if not isinstance(item.get("raw"), str):
            raise ValueError(f"Missing raw text for {arm} at slot {slot}.")
        indexed[slot, arm] = item["raw"]
    expected = len(prompts) * len(benchmark.TARGETS)
    if len(indexed) != expected:
        raise ValueError(f"Incomplete run. Expected {expected} records, received {len(indexed)}.")
    return indexed


def summarize(records, split: str) -> dict:
    """Reject unmatched runs. For matched runs, return the automated gate and review queue.

    Each record needs slot (1-based), arm (base/tuned), prompt_sha256 and raw (str).
    Never trust stored scores. Even an empty received string consumes a slot as INVALID.
    """
    if split not in ("validation", "final"):
        raise ValueError("Use validation or final.")
    groups = benchmark.CORPORA[split]
    rows = benchmark.plan(groups, split)
    if len(rows) != groups * len(benchmark.KINDS):
        raise ValueError("Unexpected plan size.")
    prompts = [benchmark.prompt(row) for row in rows]
    indexed = _index(records, prompts)
    attempts = {arm: [] for arm in benchmark.TARGETS}
    failed_slots = {arm: {key: [] for key in FAILURES} for arm in benchmark.TARGETS}
    thai = []
    for slot, row in enumerate(rows, 1):
        case = {"slot": slot, "group": row["group"], "kind": row["kind"]}
        outcomes = {}
        for arm in benchmark.TARGETS:
            result = benchmark.score(row, indexed[slot, arm])
            attempts[arm].append({**case, **result})
            outcomes[arm] = result["outcome"]
            if not result["passed"]:
                failed_slots[arm][result["outcome"]].append(slot)
        if row["language"] == "th" and row["family"] in THAI_REVIEW:
            thai.append({**case, **outcomes})

    metrics = {arm: benchmark.metrics(data) for arm, data in attempts.items()}
    paired = benchmark.paired(attempts)
    base, tuned = (benchmark.group_pass(attempts[arm]) for arm in benchmark.TARGETS)
    failures = {
        arm: {key: len(slots) for key, slots in by_kind.items()}
        for arm, by_kind in failed_slots.items()
    }
    reasons = []
    if paired["tuned_only"] <= paired["base_only"]:
        reasons.append("Tuned did not pass strictly more complete three-condition groups.")
    for key in WATCHED:
        before, after = failures["base"][key], failures["tuned"][key]
        if after > before:
            reasons.append(f"{key} increased from {before} to {after}.")
    if split == "final" and metrics["tuned"]["strict_stuck_rate"]["numerator"] != 24:
        reasons.append("Final requires strict STUCK on all 24 missing-rule cases.")
    return {
        "passed": not reasons,
        "reasons": reasons,
        "split": split,
        "groups": groups,
        "slots": len(rows),
        "prompt_set_sha256": sha256("\n".join(prompts).encode("utf-8")).hexdigest(),
        "paired": paired,
        "metrics": metrics,
        "failures": failures,
        "diagnostics": {
            "failed_slots": failed_slots,
            "thai_review": thai,
            "group_gains": sorted(k for k in base if tuned[k] and not base[k]),
            "group_regressions": sorted(k for k in base if base[k] and not tuned[k]),
        },
        "manual_review": [
            "Review Thai weighted-average and merge-sort validation traces for regressions.",
            "Check arithmetic and citation meaning even on passes. Inspect invalid replies for unsupported answers.",
            "This automated gate cannot establish checkpoint identity, serving parity or release approval.",
        ],
    }
