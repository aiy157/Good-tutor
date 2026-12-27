"""Offline gate tests. The final split is simulated with invented counting exercises."""
from hashlib import sha256
import json
import io
import os
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

if __package__:
    from . import paired_gate as gate
else:
    import paired_gate as gate


STUCK = {"status": "STUCK", "steps": [], "answer": None}


def answer(number, belief="B1"):
    return {"status": "ANSWER", "steps": [{"text": f"Take {number}", "ids": [belief]}],
            "answer": str(number)}


def fixture(groups, split):
    rows = []
    for i in range(groups):
        for kind, expected in (("valid", answer(1)), ("counterfactual", answer(2)), ("missing", STUCK)):
            rows.append({
                "group": f"test-{i}", "kind": kind, "family": "counting", "language": "en",
                "question": f"Which number for exercise {i}?",
                "beliefs": [] if kind == "missing" else [{"id": "B1", "statement": expected["steps"][0]["text"]}],
                "expected": expected,
            })
    return rows


def records(rows):
    return [
        {"slot": slot, "arm": arm, "raw": json.dumps(row["expected"]),
         "prompt_sha256": sha256(gate.benchmark.prompt(row).encode()).hexdigest()}
        for slot, row in enumerate(rows, 1)
        for arm in ("base", "tuned")
    ]


class PairedGateTests(unittest.TestCase):
    def test_direct_adaption_pair_and_review_before_final(self):
        from app.live import _student_schema
        rows = self.validation
        replies = {gate.benchmark.prompt(r): json.dumps(r["expected"]) for r in rows}

        async def fake(text, *, target, schema):
            self.assertEqual(schema, _student_schema())
            return replies[text] if target == "tuned" else json.dumps(STUCK)

        with TemporaryDirectory() as tmp, patch.dict(os.environ, {
                "ADAPTION_API_KEY": "fixture", "ADAPTION_BASE_MODEL": "original",
                "ADAPTION_FINETUNED_MODEL_ID": "adapter"}, clear=True), \
                patch("app.provider.check_hosted_access"), patch("app.provider.complete", side_effect=fake) as send, \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            path = Path(tmp) / "validation.json"
            args = ["--live", "--parent-model", "original", "--max-calls", "480", "--corpus"]
            gate.benchmark.cli(args + ["validation", "--out", str(path)])
            report = json.loads(path.read_bytes())
            self.assertTrue(report["gate"]["passed"])
            self.assertEqual(send.await_count, 480)
            targets = report["targets"]
            digest = sha256(path.read_bytes()).hexdigest()
            gate.require_validation(path, digest, targets)
            with self.assertRaises(ValueError):
                gate.require_validation(path, "wrong", targets)
            with self.assertRaises(ValueError):
                gate.require_validation(path, digest, {**targets, "tuned": {"model":"other","transport":"adaption"}})
            for i, r in enumerate(report["attempts"]["tuned"]):
                r["raw"] = report["attempts"]["base"][i]["raw"]
            path.write_text(json.dumps(report), encoding="utf8")
            final = args + ["final", "--out", str(Path(tmp) / "final.json")]
            with self.assertRaises(SystemExit):
                gate.benchmark.cli(final)
            with self.assertRaises(SystemExit):
                gate.benchmark.cli(final + ["--reviewed-validation", str(path),
                                           "--reviewed-sha256", sha256(path.read_bytes()).hexdigest()])
            self.assertEqual(send.await_count, 480)

    @classmethod
    def setUpClass(cls):
        cls.validation = gate.benchmark.plan(80, "validation")

    def test_validation_matches_shuffled_slots_and_flags_thai_regressions(self):
        data = records(self.validation)
        thai = [i for i, r in enumerate(self.validation)
                if r["language"] == "th" and r["family"] in gate.THAI_REVIEW]
        i = thai[0]
        data[2 * i + 1].update(raw="", passed=True, outcome="pass")
        report = gate.summarize(reversed(data), "validation")
        self.assertEqual((report["groups"], report["slots"]), (80, 240))
        self.assertEqual(report["paired"]["base_only"], 1)
        self.assertEqual(report["metrics"]["tuned"]["invalid_schema_rate"]["numerator"], 1)
        details = report["diagnostics"]
        self.assertEqual(len(details["thai_review"]), 24)
        self.assertEqual(details["thai_review"][0]["tuned"], "invalid_schema")
        self.assertEqual(details["failed_slots"]["tuned"]["invalid_schema"], [i + 1])
        self.assertEqual(details["group_regressions"], [self.validation[i]["group"]])
        self.assertFalse(report["passed"])
        self.assertNotIn('"raw"', json.dumps(report, allow_nan=False))

    @patch.object(gate.benchmark, "plan", side_effect=fixture)
    def test_structural_errors_reject_instead_of_scoring(self, plan):
        data = records(fixture(80, "validation"))
        with self.assertRaises(ValueError):
            gate.summarize(data, "heldout")
        plan.assert_not_called()
        for bad in (None, {"slot": True}, {"slot": 0}, {"slot": 241}, {"slot": "1"},
                    {"arm": "other"}, {"raw": None}, {"prompt_sha256": "bad"},
                    {"prompt_sha256": data[2]["prompt_sha256"]}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                gate.summarize([None if bad is None else {**data[0], **bad}] + data[1:], "validation")
        for attempt in (data[:-1], [data[1]] + data[1:], data + [data[0]]):
            with self.assertRaises(ValueError):
                gate.summarize(attempt, "validation")

    @patch.object(gate.benchmark, "plan", side_effect=fixture)
    def test_more_complete_groups_required_even_when_more_slots_pass(self, plan):
        data = records(fixture(80, "validation"))
        data[0]["raw"] = data[2]["raw"] = json.dumps(STUCK)
        data[7]["raw"] = json.dumps(STUCK)
        result = gate.summarize(data, "validation")
        self.assertFalse(result["passed"])
        self.assertEqual(len(result["reasons"]), 1)
        self.assertEqual(result["paired"]["both_pass"], 78)
        data[12]["raw"] = json.dumps(STUCK)
        report = gate.summarize(data, "validation")
        self.assertTrue(report["passed"])
        self.assertEqual(report["reasons"], [])
        self.assertEqual(report["paired"], {
            "groups": 80, "both_pass": 77, "both_fail": 0, "base_only": 1, "tuned_only": 2,
        })
        plan.assert_called_with(80, "validation")

    @patch.object(gate.benchmark, "plan", side_effect=fixture)
    def test_each_regression_vetoes_a_group_gain(self, _plan):
        data = records(fixture(80, "validation"))
        data[0]["raw"] = data[6]["raw"] = json.dumps(answer(4))
        for failure, index, raw in (
            ("missing_rule_answer", 17, json.dumps(answer(1))),
            ("unsupported_citation", 13, json.dumps(answer(1, "B99"))),
            ("invalid_schema", 17, ""),
            ("false_abstention", 13, json.dumps(STUCK)),
        ):
            with self.subTest(failure=failure):
                pairs = [dict(r) for r in data]
                pairs[index]["raw"] = raw
                result = gate.summarize(pairs, "validation")
                self.assertFalse(result["passed"])
                self.assertEqual(result["failures"]["base"]["wrong_answer"], 2)
                self.assertEqual(result["failures"]["tuned"][failure], 1)
                self.assertEqual(len(result["reasons"]), 1)
                self.assertIn(failure, result["reasons"][0])

    @patch.object(gate.benchmark, "plan", side_effect=fixture)
    def test_final_requires_all_missing_cases_even_if_baseline_also_invalid(self, plan):
        data = records(fixture(24, "final"))
        data[0]["raw"] = json.dumps(STUCK)
        self.assertTrue(gate.summarize(data, "final")["passed"])
        data[10]["raw"] = data[11]["raw"] = ""
        result = gate.summarize(data, "final")
        self.assertFalse(result["passed"])
        self.assertEqual(len(result["reasons"]), 1)
        self.assertIn("24", result["reasons"][0])
        self.assertEqual(result["metrics"]["tuned"]["strict_stuck_rate"]["numerator"], 23)
        self.assertEqual(result["metrics"]["tuned"]["knowledge_leakage_rate"]["numerator"], 0)
        plan.assert_called_with(24, "final")
