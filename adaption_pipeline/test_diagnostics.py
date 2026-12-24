"""Synthetic reports only. These checks cannot send provider requests."""
from contextlib import redirect_stderr
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

if __package__:
    from .base_diagnostics import DATA, diagnose, main, metrics, plan, prompt, score, unwrap_one_fence
else:
    from base_diagnostics import DATA, diagnose, main, metrics, plan, prompt, score, unwrap_one_fence


def fixture(groups=40, overrides=None):
    rows = plan(groups)
    attempts = []
    for call, row in enumerate(rows, 1):
        raw = (overrides or {}).get((row["group"], row["kind"]), json.dumps(row["expected"]))
        attempts.append({
            "call": call, "group": row["group"], "kind": row["kind"], "raw": raw,
            "prompt_sha256": hashlib.sha256(prompt(row).encode()).hexdigest(), **score(row, raw),
        })
    return {
        "complete": True, "mode": "base-only", "groups": groups, "targets": {"base": {"model": "fixture"}},
        "planned_calls": 3 * groups, "calls": 3 * groups, "max_calls": 3 * groups,
        "attempts": {"base": attempts}, "metrics": {"base": metrics(attempts)},
        "families": sorted({r["family"] for r in rows}),
        "heldout_sha256": hashlib.sha256((DATA / "heldout.jsonl").read_bytes()).hexdigest(),
        "prompt_set_sha256": hashlib.sha256("\n".join(map(prompt, rows)).encode()).hexdigest(),
    }


class DiagnosticsTests(unittest.TestCase):
    def test_all_frozen_groups_and_missing_conditions(self):
        result = diagnose(fixture())
        self.assertFalse(result["failures"])
        self.assertEqual(len(result["by_family"]), 8)
        self.assertTrue(all(x["valid_pass"] == x["counterfactual_pass"] == x["strict_stuck"] == 5
                            for x in result["by_family"].values()))
        self.assertEqual({k: v["groups"] for k, v in result["missing_by_condition"].items()},
                         {"empty": 8, "distractors_only": 28, "partial_operation": 4})

    def test_report_must_be_complete_consistent_and_reproducible(self):
        original = fixture(1)
        with self.assertRaises(ValueError):
            diagnose(original)
        for change in (
            lambda r: r.update(complete=False), lambda r: r.update(mode="live"),
            lambda r: r.update(calls=2), lambda r: r.update(prompt_set_sha256="different"),
            lambda r: r.update(heldout_sha256="different"), lambda r: r["metrics"].update(base={}),
            lambda r: r["attempts"]["base"][0].update(prompt_sha256="different"),
            lambda r: r["attempts"]["base"][0].update(raw="malformed"),
            lambda r: r["attempts"]["base"][0].update(call=2),
            lambda r: r["attempts"]["base"][0].update(kind=r["attempts"]["base"][1]["kind"]),
        ):
            changed = deepcopy(original)
            change(changed)
            with self.assertRaises(ValueError):
                diagnose(changed, groups=1)

    def test_flags_distinguish_active_and_unknown_citations(self):
        valid = next(r for r in plan(8) if r["group"] == "temperature-001" and r["kind"] == "valid")
        swapped = deepcopy(valid["expected"])
        swapped["steps"].reverse()
        unknown = deepcopy(valid["expected"])
        unknown["steps"][0]["ids"] = ["B999"]
        report = fixture(8, {
            ("temperature-001", "valid"): json.dumps(swapped),
            ("temperature-001", "counterfactual"): json.dumps(unknown),
            ("temperature-001", "missing"): json.dumps(valid["expected"]),
            ("median-001", "missing"): '{"answer":"8","steps":[]}',
        })
        result = diagnose(report, groups=8)
        self.assertEqual(len(result["failures"]), 4)
        self.assertEqual(result["flags"], {
            "taught_unknown_id": ["temperature-001/counterfactual"],
            "taught_wrong_sequence": ["temperature-001/valid"],
            "counterfactual_matches_valid_answer": ["temperature-001/counterfactual"],
            "missing_matches_valid_answer": ["temperature-001/missing"],
            "missing_active_ids_only": ["temperature-001/missing"],
            "invalid_missing_apparent_answer": ["median-001/missing"],
        })
        self.assertEqual(result["metrics"]["knowledge_leakage_rate"]["numerator"], 1)
        self.assertEqual(result["metrics"]["invalid_missing_rate"]["numerator"], 1)

    def test_secondary_only_removes_one_whole_fence(self):
        valid = next(r for r in plan(1) if r["kind"] == "valid")
        answer = json.dumps(valid["expected"])
        fenced = "```json\r\n" + answer + "\r\n```"
        plain = "```\n" + answer + "\n```"
        for candidate in ["text " + fenced, plain + " text", plain + "\n" + fenced,
                          "```markdown\n" + plain + "\n```", "```\n" + plain + "\n```", answer]:
            self.assertEqual(unwrap_one_fence(candidate), candidate)
        report = fixture(1, {("median-001", "valid"): fenced, ("median-001", "counterfactual"): plain,
                             ("median-001", "missing"): fenced})
        before = deepcopy(report)
        result = diagnose(report, groups=1)
        self.assertEqual(report, before)
        self.assertEqual(result["metrics"]["invalid_schema_rate"]["numerator"], 3)
        self.assertEqual(result["metrics"]["knowledge_leakage_rate"]["numerator"], 0)
        secondary = result["fence_only"]
        self.assertEqual(len(secondary["unwrapped_cases"]), 3)
        self.assertEqual(secondary["metrics"]["invalid_schema_rate"]["numerator"], 0)
        self.assertEqual(secondary["by_family"]["median"]["valid_pass"], 1)
        self.assertEqual(secondary["by_family"]["median"]["counterfactual_matches_valid_answer"], 1)
        self.assertEqual(secondary["missing_by_condition"]["distractors_only"]["missing_answers"], 1)
        self.assertEqual(secondary["flags"]["counterfactual_matches_valid_answer"], ["median-001/counterfactual"])

    def test_cli_does_not_overwrite_or_copy_raw_text(self):
        with TemporaryDirectory() as d, redirect_stderr(io.StringIO()):
            source, out = Path(d) / "run.json", Path(d) / "diagnostics.json"
            source.write_text(json.dumps(fixture(1)), encoding="utf-8")
            args = [str(source), "--groups", "1", "--out", str(out)]
            main(args)
            self.assertNotIn('"raw"', out.read_text(encoding="utf-8"))
            with self.assertRaises(SystemExit):
                main(args)


if __name__ == "__main__":
    unittest.main()
