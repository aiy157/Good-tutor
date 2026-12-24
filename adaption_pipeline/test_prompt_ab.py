"""Offline checks for spending, prompt isolation, integrity and explicit continuation."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

if __package__:
    from . import prompt_ab as ab
else:
    import prompt_ab as ab


class PromptTrial(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.enterContext(redirect_stdout(io.StringIO()))
        self.path = Path(self.enterContext(TemporaryDirectory())) / "trial.jsonl"
        self.load_key = self.enterContext(patch.object(ab.provider, "load_hosted_credentials"))
        self.grants = self.enterContext(patch.object(ab.provider, "check_hosted_access"))
        self.enterContext(patch.object(ab.provider, "preflight", return_value=ab.MODEL))
        self.post = self.enterContext(patch.object(ab.provider, "complete"))
        self.enterContext(patch.object(ab.asyncio, "sleep"))
        self.stop = '{"status":"STUCK","answer":null,"steps":[]}'
        self.post.return_value = self.stop
        self.rows, self.jobs, self.header = ab.prepare()

    def test_dry_run_underbudget_and_existing_file_never_call_provider(self):
        ab.main(["--dry-run"])
        with self.assertRaises(ValueError):
            ab.main(["--live", str(self.path), "--max-calls", "383"])
        self.path.write_text("original", encoding="utf8")
        with self.assertRaises(ValueError):
            ab.main(["--live", str(self.path), "--max-calls", "384"])
        self.assertEqual(self.path.read_text(encoding="utf8"), "original")
        self.post.assert_not_called()
        self.grants.assert_not_called()
        self.load_key.assert_not_called()

    def test_only_instructions_differ_in_each_pair(self):
        self.assertEqual(len(self.jobs), ab.N)
        self.assertNotEqual(self.header["prompts"]["base"], self.header["prompts"]["candidate"])
        starts = []
        for i, row in enumerate(self.rows):
            jobs = self.jobs[4*i:4*i+4]
            starts.append((jobs[0][0]["arm"], jobs[0][0]["route"]))
            self.assertEqual({(key["arm"], key["route"]) for key, _ in jobs},
                             {(arm, route) for arm in ab.ARMS for route in ab.ROUTES})
            for key, text in jobs:
                self.assertEqual(json.loads(text.splitlines()[-1]), {k: row[k] for k in ("question", "beliefs")})
                if key["arm"] == "base":
                    self.assertEqual(text, ab.prompt(row))
        self.assertEqual(set(ab.Counter(starts).values()), {24})

    def test_failure_saves_siblings_and_requires_explicit_resume(self):
        self.post.side_effect = [self.stop, ValueError("private"), self.stop, self.stop]
        with self.assertRaises(RuntimeError):
            ab.main(["--live", str(self.path), "--max-calls", "384"])
        self.assertEqual(self.post.await_count, 4)
        self.assertNotIn("private", self.path.read_text(encoding="utf8"))
        saved, used = ab.load(self.path, self.jobs, self.header)
        self.assertEqual((set(saved), used), ({1, 3, 4}, 4))
        progress = ab.status(self.path, self.jobs, self.header)
        self.assertEqual(progress["missing"], 381)
        self.assertEqual(progress["minimum_total_cap_if_stopped"], 385)
        self.assertFalse(progress["ready_for_offline_review"])
        with self.assertRaises(ValueError):
            ab.review(self.path, self.rows, self.jobs, self.header)
        with self.assertRaises(ValueError):
            ab.main(["--resume", str(self.path), "--max-calls", "384"])
        self.assertEqual(self.post.await_count, 4)
        self.post.reset_mock()
        self.post.side_effect = None
        ab.main(["--resume", str(self.path), "--max-calls", "385"])
        self.assertEqual(self.post.await_count, 381)
        self.assertEqual(self.post.await_args_list[0].args[0], self.jobs[1][1])
        summary = ab.review(self.path, self.rows, self.jobs, self.header)
        self.assertTrue(ab.status(self.path, self.jobs, self.header)["ready_for_offline_review"])
        self.assertEqual(summary["attempts"], 385)
        self.assertEqual(set(summary["results"]), set(ab.ROUTES))
        with self.assertRaises(ValueError):
            ab.main(["--resume", str(self.path), "--max-calls", "386"])
        self.assertEqual(self.post.await_count, 381)

    def test_modified_prompt_hash_duplicate_or_changed_schema_rejected(self):
        first = {**self.jobs[0][0], "raw": self.stop}
        for entries in ([{**first, "prompt_sha256": "different"}], [first, first],
                        [dict(first, call=-1)], [dict(first, kind="unknown")]):
            self.path.write_text("\n".join(map(json.dumps, [self.header, *entries])), encoding="utf8")
            with self.assertRaises(ValueError):
                ab.load(self.path, self.jobs, self.header)
        self.path.write_text(json.dumps(self.header), encoding="utf8")
        with self.assertRaises(ValueError):
            ab.load(self.path, self.jobs, {**self.header, "schema_sha256": "changed"})
        self.post.assert_not_called()

