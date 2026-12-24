"""Offline tests. Provider functions are intercepted before any network request."""

from contextlib import redirect_stderr, redirect_stdout
import csv
import hashlib
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

if __package__:
    from .check_student import CASES, QUESTION, check
    from .compare_models import cli, metrics, plan, score
    from .generate_dataset import DATA, pairs, prompt, splits
else:
    from check_student import CASES, QUESTION, check
    from compare_models import cli, metrics, plan, score
    from generate_dataset import DATA, pairs, prompt, splits

from app.live import StudentReply, student_prompt


class StudentSmokeTests(unittest.TestCase):
    def test_local_results_are_reproducible_from_saved_replies(self):
        evidence = DATA.parent / "evidence"
        current = json.loads((evidence / "qwen3-current.json").read_text(encoding="utf-8"))
        self.assertTrue(current["complete"])
        self.assertEqual(current["question"], QUESTION)
        for row, (kind, rules, answer) in zip(current["attempts"], CASES, strict=True):
            beliefs = [{"id": f"B{i}", "statement": rule} for i, rule in enumerate(rules, 1)]
            self.assertEqual(row["kind"], kind)
            self.assertEqual(row["prompt"], student_prompt(QUESTION, beliefs))
            self.assertEqual(hashlib.sha256(row["prompt"].encode()).hexdigest(), row["prompt_sha256"])
            self.assertEqual(check(row["reply"], answer), "pass")

    def test_known_incorrect_outputs_are_rejected(self):
        evidence = DATA.parent / "evidence"
        wrong = json.loads((evidence / "qwen3-answer-first.json").read_text(encoding="utf-8"))
        self.assertEqual(check(wrong["attempts"][0]["reply"], "65"), "unexpected_answer")
        placeholder = json.loads((evidence / "qwen3-steps-first.json").read_text(encoding="utf-8"))
        self.assertEqual(check(placeholder["attempts"][1]["reply"], "70"), "invalid_schema")


class CorpusTests(unittest.TestCase):
    def test_files_match_current_templates(self):
        train, test = splits()
        self.assertEqual((len(train), len(test)), (1260, 120))
        with (DATA / "train.csv").open(encoding="utf-8", newline="") as f:
            header, *rows = csv.reader(f)
        self.assertEqual(header, ["prompt", "completion"])
        self.assertEqual([tuple(row) for row in rows], list(pairs(train)))
        for _, completion in rows:
            StudentReply.model_validate_json(completion)
        summary = json.loads((DATA / "summary.json").read_text(encoding="utf-8"))
        for file, details in summary["files"].items():
            self.assertEqual(details["sha256"], hashlib.sha256((DATA / file).read_bytes()).hexdigest())

    def test_groups_change_only_knowledge(self):
        train, test = splits()
        for rows in (train, test):
            groups = {}
            for row in rows:
                groups.setdefault(row["group"], {})[row["kind"]] = row
                public = json.loads(prompt(row).splitlines()[-1])
                self.assertEqual(public, {k: row[k] for k in ("question", "beliefs")})
            for group in groups.values():
                self.assertEqual(len({r["question"] for r in group.values()}), 1)
                self.assertNotEqual(group["valid"]["expected"]["answer"],
                                    group["counterfactual"]["expected"]["answer"])
                self.assertIsNone(group["missing"]["expected"]["answer"])
                if group["missing"]["beliefs"]:
                    self.assertEqual([b["id"] for b in group["valid"]["beliefs"]],
                                     [b["id"] for b in group["missing"]["beliefs"]])

    def test_independent_answer_spot_checks(self):
        # Hand-worked keys for all eight held-out families, checked without the solver.
        first = {"median": ("8", "20"), "handshakes": ("15", "30"), "clock": ("3", "5"),
                 "temperature": ("41", "39"), "letters": ("1", "4"), "robot": ("-5", "7"),
                 "latch": ("open", "locked"), "priority": ("[3, 1, 2]", "[2, 3, 1]")}
        for row in plan(8):
            if row["kind"] != "missing":
                self.assertEqual(row["expected"]["answer"], first[row["family"]][row["kind"] == "counterfactual"])


class BenchmarkTests(unittest.TestCase):
    def test_base_dry_run_and_invalid_arguments_never_load_the_key(self):
        with patch("app.provider.load_hosted_credentials") as load, \
                patch("app.provider.complete") as send, patch.dict(os.environ, {}, clear=True), \
                redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            cli(["--dry-run", "--base-only"])
            self.assertEqual(json.loads(out.getvalue())["planned_calls"], 120)
            for args in (
                ["--dry-run", "--base-only", "--local-adaption"],
                ["--dry-run", "--google-dns"],
                ["--live", "--local-adaption", "--out", "unused.json", "--max-calls", "240"],
                ["--live", "--base-only", "--local-adaption", "--out", "unused.json", "--max-calls", "119"],
            ):
                with self.assertRaises(SystemExit):
                    cli(args)
            with patch.dict(os.environ, {"BASE_CHAT_URL": "https://fixture.invalid/chat/completions"}), \
                    self.assertRaises(SystemExit):
                cli(["--live", "--base-only", "--local-adaption", "--out", "unused.json", "--max-calls", "120"])
            load.assert_not_called()
            send.assert_not_called()

    def test_base_only_is_one_pass_and_never_touches_the_tuned_model(self):
        fixtures = {prompt(r): json.dumps(r["expected"]) for r in plan(2)}
        async def fake(text, *, target):
            self.assertEqual(target, "base")
            return fixtures[text]

        with TemporaryDirectory() as tmp, patch.dict(os.environ, {}, clear=True), \
                patch("app.provider.preflight", side_effect=str) as configure, \
                patch("app.provider.load_hosted_credentials") as load, \
                patch("app.provider.check_hosted_access") as check_access, \
                patch("app.provider.complete", side_effect=fake) as post, \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            out = Path(tmp) / "base.json"
            args = ["--live", "--base-only", "--local-adaption", "--groups", "2",
                    "--max-calls", "6", "--out", str(out)]
            cli(args)
            with self.assertRaises(SystemExit):
                cli(args)
            configure.assert_called_once_with("base")
            check_access.assert_awaited_once_with(base_only=True)
            load.assert_called_once_with(DATA.parents[1] / ".env")
            self.assertEqual(post.await_count, 6)
            report = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(report["mode"], "base-only")
            self.assertTrue(report["complete"])
            self.assertNotIn("paired", report)
            self.assertEqual(list(report["targets"]), ["base"])
            self.assertEqual(report["metrics"]["base"]["all_three_passed"]["numerator"], 2)
            self.assertEqual(len(report["attempts"]["base"]), 6)

    def test_wrong_or_unknown_citation_is_unsupported(self):
        case = next(r for r in plan(8) if r["kind"] == "valid" and r["family"] == "temperature")
        answer = case["expected"]
        for bid in ("B999", answer["steps"][1]["ids"][0]):
            modified = json.loads(json.dumps(answer))
            modified["steps"][0]["ids"] = [bid]
            self.assertEqual(score(case, json.dumps(modified))["outcome"], "unsupported_citation")

    def test_no_free_pass_for_stuck_invalid_or_leaking(self):
        rows = plan(1)
        for reply, metric, hits in (
            ('{"status":"STUCK","answer":null,"steps":[]}', "false_abstention_rate", 2),
            ('{"status":"ANSWER","answer":"8","steps":[{"text":"answer","ids":["B99"]}]}',
             "knowledge_leakage_rate", 1),
            ("not json", "invalid_schema_rate", 3),
        ):
            report = metrics([{**r, **score(r, reply)} for r in rows])
            self.assertEqual(report[metric]["numerator"], hits)
            self.assertEqual(report["all_three_passed"]["numerator"], 0)
            self.assertEqual(report["valid_solve_accuracy"]["denominator"], 1)

    def test_dry_and_over_budget_send_nothing(self):
        with patch("app.provider.complete") as send, redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            cli(["--dry-run"])
            with self.assertRaises(SystemExit):
                cli(["--live", "--groups", "8", "--max-calls", "47", "--out", "unused.json"])
            send.assert_not_called()

    def test_live_path_with_injected_offline_responses(self):
        fixtures = {prompt(r): json.dumps(r["expected"]) for r in plan(2)}
        async def fake(text, *, target):
            return fixtures[text] if target == "base" else "INVALID"

        with TemporaryDirectory() as tmp, patch("app.provider.preflight", side_effect=str), \
                patch("app.provider.complete", side_effect=fake), redirect_stdout(io.StringIO()), \
                redirect_stderr(io.StringIO()):
            out = Path(tmp) / "result.json"
            cli(["--live", "--groups", "2", "--max-calls", "12", "--out", str(out)])
            report = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(report["calls"], 12)
        self.assertEqual(report["paired"]["base_only"], 2)
        self.assertEqual(report["metrics"]["tuned"]["invalid_schema_rate"]["numerator"], 6)
        hashes = [[r["prompt_sha256"] for r in rows] for rows in report["attempts"].values()]
        self.assertEqual(hashes[0], hashes[1])

    def test_provider_failure_never_falls_back(self):
        with TemporaryDirectory() as tmp, patch("app.provider.preflight", side_effect=str), \
                patch("app.provider.complete", side_effect=ValueError("sensitive")) as send, \
                redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            out = Path(tmp) / "partial.json"
            try:
                cli(["--live", "--groups", "1", "--max-calls", "6", "--out", str(out)])
            finally:
                self.assertEqual(send.call_count, 1)
                raw = out.read_text(encoding="utf-8")
                self.assertNotIn("sensitive", raw)
                self.assertFalse(json.loads(raw)["complete"])
                self.assertNotIn("metrics", json.loads(raw))


if __name__ == "__main__":
    unittest.main()
