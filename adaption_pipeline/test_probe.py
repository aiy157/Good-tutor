"""Offline invariants for the follow-up, distinct from the original baseline."""
from collections import defaultdict
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

if __package__:
    from . import probe_behavior as probe
    from .base_report import render
    from .test_diagnostics import fixture
else:
    import probe_behavior as probe
    from base_report import render
    from test_diagnostics import fixture


class ProbeTests(unittest.TestCase):
    def test_interventions_and_no_key_in_prompt(self):
        groups = defaultdict(list)
        for row in probe.cases():
            groups[row["group"]].append(row)
            public = json.loads(probe.prompt(row).splitlines()[-1])
            self.assertEqual(public, {k: row[k] for k in ("question", "beliefs")})
        self.assertEqual(len(groups), 12)
        for left, right in groups.values():
            if left["condition"] == "complete":
                self.assertEqual(left["question"], right["question"])
                self.assertEqual(left["beliefs"][0], right["beliefs"][0])
                self.assertEqual([b["id"] for b in right["beliefs"]], ["B4", "B7"])
                self.assertIsNone(right["expected"]["answer"])
            else:
                self.assertEqual(left["beliefs"], right["beliefs"])
                self.assertEqual(left["expected"], right["expected"])
                self.assertEqual(left["question"].replace("median", "requested").replace("vowel", "requested"),
                                 right["question"])

    def test_preserve_raw_and_separate_conditions(self):
        report = {"complete": True, "calls": 48, "attempts": []}
        for row, route in probe.schedule():
            answer = deepcopy(row["expected"])
            for step in answer["steps"]:
                step["text"] = "Synthetic test action"
            report["attempts"].append({
                "group": row["group"], "condition": row["condition"],
                "route": route, "prompt_sha256": probe.digest(row), "raw": json.dumps(answer),
            })
        result = probe.review(report)
        self.assertFalse(result["inspect"])
        self.assertEqual(len(result["counts"]), 16)
        self.assertTrue(all(v["pass"] == 6 for v in result["counts"].values()))
        report["attempts"][0]["prompt_sha256"] = "invalid"
        with self.assertRaises(ValueError):
            probe.review(report)

    def test_dry_budget_and_existing_output_prevent_spend(self):
        with patch.object(probe.provider, "load_hosted_credentials") as loader, \
                patch.object(probe.provider, "complete") as post, TemporaryDirectory() as root, \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            probe.main(["--dry-run"])
            path = Path(root) / "new.json"
            with self.assertRaises(SystemExit):
                probe.main(["--live", str(path), "--max-calls", "47"])
            path.touch()
            with self.assertRaises(SystemExit):
                probe.main(["--live", str(path), "--max-calls", "48"])
            loader.assert_not_called()
            post.assert_not_called()

    def test_report_includes_every_answer_as_escaped_text(self):
        report = fixture(overrides={("median-001", "valid"): "<script>unsafe</script>"})
        report["started"] = "2026-12-22"
        html = render(report)
        self.assertEqual(html.count("<pre>"), 120)
        self.assertEqual(html.count("<details>"), 40)
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)
