"""Synthetic, offline checks for prompt-pair diagnostics."""
import json
import unittest

if __package__:
    from .ab_stats import analyze
else:
    from ab_stats import analyze


STUCK = {"status": "STUCK", "steps": [], "answer": None}


def answer(value):
    return {"status": "ANSWER", "steps": [{"text": f"Take {value}", "ids": ["B4"]}], "answer": str(value)}


def fixture(groups=2, routes=("raw",)):
    rows, attempts = [], []
    for i in range(groups):
        group = f"group-{i}"
        for kind, expected in (("valid", answer(8)), ("counterfactual", answer(5)), ("missing", STUCK)):
            case = {"group": group, "kind": kind}
            rows.append({**case, "family": f"family-{i % 2}", "language": ("en", "th")[i % 2],
                         "expected": expected})
            for route in routes:
                for arm in ("base", "candidate"):
                    attempts.append({**case, "arm": arm, "route": route, "raw": json.dumps(expected)})
    return rows, attempts


class PairedPromptTests(unittest.TestCase):
    def test_routes_and_fences_are_separate(self):
        rows, attempts = fixture(routes=("raw", "structured"))
        attempts[0]["raw"] = "```json\n" + attempts[0]["raw"] + "\n```"
        original = attempts[0]["raw"]
        result = analyze(rows, attempts[::-1])
        self.assertEqual(attempts[0]["raw"], original)
        self.assertEqual(result["raw"]["strict"]["paired"]["candidate_only"], 1)
        self.assertEqual(result["raw"]["strict"]["examples"]["wins"], ["group-0"])
        self.assertEqual(result["raw"]["fence_only"]["paired"]["both_pass"], 2)
        self.assertEqual(result["structured"]["strict"]["paired"]["both_pass"], 2)
        self.assertEqual(result["structured"]["strict"]["paired"]["mcnemar_exact_p"], 1)

    def test_comparison_counts_whole_groups_and_flags_failures(self):
        rows, attempts = fixture(4)
        attempts[2]["raw"] = json.dumps(STUCK)
        attempts[11]["raw"] = json.dumps(answer(8))
        attempts[14]["raw"] = json.dumps(answer(8))
        attempts[17]["raw"] = '{"status":"ANSWER","answer":"8"}'
        result = analyze(rows, attempts)["raw"]["strict"]
        self.assertEqual(result["paired"], {
            "groups": 4, "both_pass": 1, "base_only": 1, "candidate_only": 1,
            "both_fail": 1, "mcnemar_exact_p": 1,
        })
        self.assertEqual(result["examples"]["regressions"], ["group-1"])
        self.assertEqual(result["examples"]["base"]["false_stops"], ["group-0/counterfactual"])
        self.assertEqual(result["examples"]["base"]["counterfactual_matches_valid"], ["group-2"])
        self.assertEqual(result["examples"]["candidate"]["missing_answers"], ["group-1"])
        self.assertEqual(result["examples"]["candidate"]["invalid_missing_apparent_answer"], ["group-2"])
        self.assertEqual(result["by_family"]["family-0"]["base"]["counterfactual_pass"], 0)
        self.assertEqual(result["by_language"]["th"]["candidate"]["missing_answers"], 1)
        self.assertEqual(result["metrics"]["candidate"]["knowledge_leakage_rate"]["numerator"], 1)
        self.assertEqual(result["metrics"]["candidate"]["invalid_missing_rate"]["numerator"], 1)

    def test_two_sided_exact_conditional_test(self):
        rows, attempts = fixture(6)
        for attempt in attempts:
            if attempt["arm"] == "base" and attempt["kind"] == "counterfactual":
                attempt["raw"] = json.dumps(STUCK)
        self.assertEqual(analyze(rows, attempts)["raw"]["strict"]["paired"]["mcnemar_exact_p"], 0.03125)

    def test_incomplete_duplicate_and_foreign_data_rejected(self):
        rows, attempts = fixture(routes=("raw", "structured"))
        for cases, sample in (
            (rows, []), ([], attempts), (rows[:-1], attempts), (rows + [rows[0]], attempts),
            (rows, attempts[:-1]), (rows, attempts + [attempts[0]]), (rows, [attempts[1]] + attempts[1:]),
            (rows, [{**attempts[0], "group": "other"}] + attempts[1:]),
            (rows, [{**attempts[0], "arm": "tuned"}] + attempts[1:]),
            (rows, [{**attempts[0], "route": "mock"}] + attempts[1:]),
            ([{**rows[0], "language": "th"}] + rows[1:], attempts),
        ):
            with self.assertRaises(ValueError):
                analyze(cases, sample)
