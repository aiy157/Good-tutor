"""Exercise the paired replay using synthetic inputs, without API access."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

if __package__:
    from . import compare_validation as trial
else:
    import compare_validation as trial


class Comparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = trial.hosted.prepare("gemma-4-31b-it")

    def setUp(self):
        self.enterContext(patch.object(trial.hosted, "prepare", return_value=self.plan))
        self.enterContext(patch.object(trial.hosted.provider, "complete", side_effect=AssertionError))
        root = Path(self.enterContext(TemporaryDirectory()))
        self.gemma = root / "gemma.jsonl"
        self.deepseek = root / "deepseek.jsonl"

    def write(self, path, failures):
        rows, jobs, header = self.plan
        if path == self.deepseek:
            header = dict(header, model="deepseek-v4.1-flash-1017")
        records = [header]
        for row, (key, _) in zip(rows, jobs, strict=True):
            reply = {"raw": json.dumps(row["expected"]), "usage": {}}
            if (row["group"], row["kind"]) in failures:
                reply = {"error": "ProviderError", "reason": "Incomplete or unsupported provider response."}
            records.append(dict(key, **reply, elapsed_ms=1))
        path.write_text("\n".join(map(json.dumps, records)), encoding="utf-8")
        result = trial.hosted.review(path, rows, jobs, header)
        path.with_suffix(".json").write_text(json.dumps(result), encoding="utf-8")

    def test_multiple_failures_count_once_per_group(self):
        first, second, third = sorted({r["group"] for r in self.plan[0]})[:3]
        self.write(self.gemma, {(first, "valid"), (first, "missing"), (second, "missing")})
        self.write(self.deepseek, {(second, "valid"), (third, "missing")})
        result = trial.compare(self.gemma, self.deepseek)
        self.assertEqual(result["paired"]["all_three"], {
            "both_pass": 17, "gemma_only": 1, "deepseek_only": 1, "both_fail": 1,
        })
        self.assertEqual(result["paired"]["missing"]["both_fail"], 0)
        self.assertEqual(result["gemma"]["passed_slots"], 57)
        self.assertEqual(result["gemma"]["answered_on_missing"], 0)
        self.assertEqual(len(result["gemma"]["unusable_calls"]), 3)

    def test_reject_changed_prompt_schema_model_or_report(self):
        self.write(self.gemma, set())
        rows, jobs, header = self.plan
        original = self.gemma.read_text(encoding="utf-8")
        for field in (header["model"], header["schema_sha256"], jobs[0][0]["prompt_sha256"]):
            self.gemma.write_text(original.replace(field, "changed"), encoding="utf-8")
            with self.assertRaises(ValueError):
                trial._checked(self.gemma, rows, jobs, header)
        self.gemma.write_text(original, encoding="utf-8")
        self.gemma.with_suffix(".json").write_text("{}", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "published report"):
            trial._checked(self.gemma, rows, jobs, header)

    def test_pairing_uses_group_ids(self):
        a = {"a": True, "b": False}
        self.assertEqual(trial.paired(a, {"b": False, "a": True})["both_pass"], 1)
        with self.assertRaises(ValueError):
            trial.paired(a, {"a": True, "c": False})

    def test_published_counts(self):
        result = trial.compare()
        self.assertEqual((result["groups"], result["families"]), (20, 10))
        columns = ("both_pass", "gemma_only", "deepseek_only", "both_fail")
        for key, expected in {
            "all_three": (5, 2, 6, 7),
            "valid": (19, 1, 0, 0),
            "counterfactual": (8, 0, 7, 5),
            "missing": (14, 2, 3, 1),
        }.items():
            self.assertEqual(result["paired"][key], dict(zip(columns, expected, strict=True)))
