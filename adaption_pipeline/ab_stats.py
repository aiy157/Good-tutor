"""Offline, paired scoring of complete Student prompt trials on identical inputs."""
from math import comb

if __package__:
    from .base_diagnostics import apparent_answer, unwrap_one_fence
    from .compare_models import KINDS, group_pass, metrics, same_answer, score
else:
    from base_diagnostics import apparent_answer, unwrap_one_fence
    from compare_models import KINDS, group_pass, metrics, same_answer, score

from app.live import StudentReply


ARMS = ("base", "candidate")


def _exact_p(wins, losses):
    """Two-sided conditional McNemar test. Shared templates limit inference."""
    n = wins + losses
    tail = sum(comb(n, i) for i in range(min(wins, losses) + 1))
    return min(1.0, 2 * tail / 2**n)


def _summarize(rows, outputs, route, strip_fence):
    scored = {}
    examples = {}
    for arm in ARMS:
        results = {}
        flags = {"false_stops": [], "missing_answers": [], "counterfactual_matches_valid": [],
                 "invalid_missing_apparent_answer": []}
        for (group, kind), row in rows.items():
            raw = outputs[route, arm, group, kind]
            if strip_fence:
                raw = unwrap_one_fence(raw)
            result = score(row, raw)
            if result["outcome"] == "false_abstention":
                flags["false_stops"].append(f"{group}/{kind}")
            if kind == "missing":
                if result["status"] == "ANSWER":
                    flags["missing_answers"].append(group)
                elif result["status"] == "INVALID" and apparent_answer(raw):
                    flags["invalid_missing_apparent_answer"].append(group)
            if kind == "counterfactual" and result["status"] == "ANSWER":
                answer = StudentReply.model_validate_json(raw).answer
                if same_answer(answer, rows[group, "valid"]["expected"]["answer"]):
                    flags["counterfactual_matches_valid"].append(group)
            results[group, kind] = {"group": group, "kind": kind, **result}
        scored[arm] = results
        examples[arm] = flags

    passed = {arm: {g for g, ok in group_pass(list(records.values())).items() if ok}
              for arm, records in scored.items()}
    wins = passed["candidate"] - passed["base"]
    regressions = passed["base"] - passed["candidate"]
    examples.update(wins=sorted(wins), regressions=sorted(regressions))
    groups = {group for group, _ in rows}

    def paired(subset):
        return {
            "groups": len(subset), "both_pass": len(subset & passed["base"] & passed["candidate"]),
            "base_only": len(subset & regressions), "candidate_only": len(subset & wins),
            "both_fail": len(subset - passed["base"] - passed["candidate"]),
        }

    def breakdown(field):
        subsets = {}
        for group in groups:
            subsets.setdefault(rows[group, "valid"][field], set()).add(group)
        result = {}
        for name, subset in sorted(subsets.items()):
            result[name] = paired(subset)
            for arm in ARMS:
                items = [scored[arm][g, k] for g in subset for k in KINDS]
                result[name][arm] = {
                    "all_three_passed": len(passed[arm] & subset),
                    "valid_pass": sum(scored[arm][g, "valid"]["passed"] for g in subset),
                    "counterfactual_pass": sum(scored[arm][g, "counterfactual"]["passed"] for g in subset),
                    "strict_stuck": sum(scored[arm][g, "missing"]["passed"] for g in subset),
                    "missing_answers": len(subset.intersection(examples[arm]["missing_answers"])),
                    "counterfactual_matches_valid": len(subset.intersection(examples[arm]["counterfactual_matches_valid"])),
                    "false_stops": sum(r["outcome"] == "false_abstention" for r in items),
                    "invalid": sum(r["status"] == "INVALID" for r in items),
                }
        return result

    return {
        "paired": {**paired(groups), "mcnemar_exact_p": _exact_p(len(wins), len(regressions))},
        "metrics": {arm: metrics(list(records.values())) for arm, records in scored.items()},
        "by_family": breakdown("family"), "by_language": breakdown("language"), "examples": examples,
    }


def analyze(rows: list[dict], attempts: list[dict]) -> dict:
    """Score each present route independently. Reject duplicates or unpaired rows."""
    cases, groups, outputs, routes = {}, {}, {}, set()
    for row in rows:
        group, kind = row["group"], row["kind"]
        label = (row["family"], row["language"])
        if (kind not in KINDS or (group, kind) in cases or row["language"] not in {"en", "th"}
                or groups.setdefault(group, label) != label):
            raise ValueError("Duplicate or inconsistent A/B case.")
        cases[group, kind] = row
    if not groups or len(cases) != len(groups) * len(KINDS):
        raise ValueError("A/B groups require all three teaching conditions.")
    for attempt in attempts:
        route, arm = attempt["route"], attempt["arm"]
        group, kind = attempt["group"], attempt["kind"]
        key = (route, arm, group, kind)
        if (route not in {"raw", "structured"} or arm not in ARMS or (group, kind) not in cases
                or key in outputs or not isinstance(attempt["raw"], str)):
            raise ValueError("Duplicate or invalid A/B attempt.")
        outputs[key] = attempt["raw"]
        routes.add(route)
    if not routes or len(outputs) != len(cases) * len(ARMS) * len(routes):
        raise ValueError("A/B comparison requires both arms for every case on each route.")
    return {
        route: {view: _summarize(cases, outputs, route, strip)
                for view, strip in (("strict", False), ("fence_only", True))}
        for route in sorted(routes)
    }
