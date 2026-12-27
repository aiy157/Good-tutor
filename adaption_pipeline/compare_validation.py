"""Re-score the two published Adaption hosted validation journals offline."""
import json
from pathlib import Path

if __package__:
    from . import hosted_validation as hosted
    from .compare_models import KINDS, group_pass
else:
    import hosted_validation as hosted
    from compare_models import KINDS, group_pass

EVIDENCE = Path(__file__).resolve().parent / "evidence"
GEMMA = EVIDENCE / "gemma-base-20261227.jsonl"
DEEPSEEK = EVIDENCE / "deepseek-v41-validation-20261224.jsonl"


def _checked(path, rows, jobs, header):
    # review regenerates scores from raw replies and validates the header and every slot.
    result = hosted.review(path, rows, jobs, header)
    if result["attempts"] != len(jobs):
        raise ValueError("Expected exactly one attempt per slot.")
    if result != json.loads(path.with_suffix(".json").read_text(encoding="utf-8")):
        raise ValueError("Journal digest or re-scored results differ from the published report.")
    failures = {(item["group"], item["kind"]) for item in result["failed_cases"]}
    scores = [dict(row, passed=(row["group"], row["kind"]) not in failures) for row in rows]
    by_group = {"all_three": group_pass(scores)}
    for kind in KINDS:
        by_group[kind] = {r["group"]: r["passed"] for r in scores if r["kind"] == kind}
    return by_group, {
        "model": header["model"],
        "passed_slots": len(scores) - len(failures),
        "unusable_calls": result["unusable_calls"],
        "answered_on_missing": result["metrics"]["knowledge_leakage_rate"]["numerator"],
        "false_abstentions": result["metrics"]["false_abstention_rate"]["numerator"],
    }


def paired(gemma, deepseek):
    if not gemma or gemma.keys() != deepseek.keys():
        raise ValueError("Expected identical nonempty group sets.")
    cells = {"both_pass": 0, "gemma_only": 0, "deepseek_only": 0, "both_fail": 0}
    for group, g in gemma.items():
        d = deepseek[group]
        if g == d:
            cell = "both_pass" if g else "both_fail"
        else:
            cell = "gemma_only" if g else "deepseek_only"
        cells[cell] += 1
    return cells


def compare(gemma=GEMMA, deepseek=DEEPSEEK):
    # Require one regenerated schedule, input payload and schema. Only the model ID differs.
    rows, jobs, header = hosted.prepare("gemma-4-31b-it")
    if len(jobs) != 60 or len({key["prompt_sha256"] for key, _ in jobs}) != 60:
        raise ValueError("Expected 60 distinct validation prompts.")
    left, g = _checked(gemma, rows, jobs, header)
    right, d = _checked(deepseek, rows, jobs, dict(header, model="deepseek-v4.1-flash-1017"))
    return {
        "inputs": {k: v for k, v in header.items() if k != "model"},
        "groups": len(left["all_three"]),
        "families": len({row["family"] for row in rows}),
        "gemma": g,
        "deepseek": d,
        "paired": {key: paired(left[key], right[key]) for key in left},
    }


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
