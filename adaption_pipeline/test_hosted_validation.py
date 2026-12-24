"""Check routing and journal integrity without starting an inference runtime."""
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

if __package__:
    from . import hosted_validation as hosted
else:
    import hosted_validation as hosted


class HostedTrial(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"ADAPTION_BASE_MODEL": "web",
                                                 "ADAPTION_API_KEY": "dummy"}, clear=True))
        self.path = Path(self.enterContext(TemporaryDirectory())) / "journal.jsonl"
        self.enterContext(redirect_stdout(StringIO()))
        self.load = self.enterContext(patch.object(hosted.provider, "load_hosted_credentials"))
        self.grants = self.enterContext(patch.object(hosted.provider, "check_hosted_access"))
        self.send = self.enterContext(patch.object(hosted.provider, "complete"))
        self.enterContext(patch.object(hosted.asyncio, "sleep"))
        self.args = ["--model", "chosen", "--live", str(self.path)]

    def test_explicit_selection_schema_only_and_no_mutation_of_web_model(self):
        rows, jobs, header = hosted.prepare("chosen")
        self.assertEqual(len(jobs), 60)
        self.assertEqual(len({r["family"] for r in rows}), 10)
        answers = {hosted.prompt(r): json.dumps(r["expected"]) for r in rows}

        async def reply(text, *, target, schema):
            self.assertEqual(hosted.provider.preflight(target), "chosen")
            self.assertEqual(schema, hosted._student_schema())
            self.assertEqual(set(json.loads(text.splitlines()[-1])), {"question", "beliefs"})
            return answers[text]

        self.send.side_effect = reply
        hosted.main(self.args + ["--max-calls", "60"])
        self.assertEqual(os.environ["ADAPTION_BASE_MODEL"], "web")
        self.grants.assert_awaited_once_with(base_only=True)
        self.assertEqual(self.send.await_count, 60)
        report = hosted.review(self.path, rows, jobs, header)
        self.assertEqual(report["metrics"]["all_three_passed"]["numerator"], 20)
        for lang in ("en", "th"):
            self.assertEqual(report["by_language"][lang]["strict_stuck_rate"]["numerator"], 10)
        with self.assertRaises(ValueError):
            hosted.review(self.path, rows, jobs, dict(header, model="other"))

    def test_no_fallback_or_call_without_budget(self):
        with self.assertRaises(ValueError):
            hosted.main(self.args + ["--max-calls", "59"])
        with patch.dict(os.environ, {"BASE_CHAT_URL": "http://localhost:8822/v1/chat/completions"}), \
                self.assertRaises(ValueError):
            hosted.main(self.args + ["--max-calls", "60"])
        self.load.assert_not_called()
        self.grants.side_effect = hosted.provider.ProviderError("Unavailable")
        with self.assertRaises(hosted.provider.ProviderError):
            hosted.main(self.args + ["--max-calls", "60"])
        self.assertFalse(self.path.exists())
        self.assertEqual(os.environ["ADAPTION_BASE_MODEL"], "web")
        self.send.assert_not_called()

    def test_incomplete_envelope_is_a_failure_and_never_retried(self):
        rows, jobs, header = hosted.prepare("chosen")
        failed = next(i for i, row in enumerate(rows) if row["kind"] == "missing")
        replies = [json.dumps(row["expected"]) for row in rows]
        replies[failed] = hosted.provider.ProviderError("Incomplete or unsupported provider response.")
        self.send.side_effect = replies
        hosted.main(self.args + ["--max-calls", "60"])
        report = hosted.review(self.path, rows, jobs, header)
        self.assertEqual((report["attempts"], report["replies"]), (60, 59))
        self.assertEqual(report["unusable_calls"], [failed+1])
        self.assertEqual(report["metrics"]["invalid_missing_rate"]["numerator"], 1)
        self.assertEqual(report["metrics"]["strict_stuck_rate"]["numerator"], 19)
        with self.assertRaises(ValueError):
            hosted.main(["--model", "chosen", "--resume", str(self.path), "--max-calls", "60"])
        self.assertEqual(self.send.await_count, 60)
