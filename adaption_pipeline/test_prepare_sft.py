"""Offline checks for the bilingual pilot, isolated final exam and CLI guards."""
from collections import defaultdict
from contextlib import redirect_stdout, redirect_stderr
import csv
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

if __package__:
    from . import prepare_sft as pilot
    from .compare_models import cli
else:
    import prepare_sft as pilot
    from compare_models import cli


class PilotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.train, cls.validation, cls.final = pilot.build()

    def test_export_and_prompt_boundary(self):
        with TemporaryDirectory() as tmp:
            pilot.write(Path(tmp))
            for file in Path(tmp).iterdir():
                self.assertEqual(file.read_bytes(), (pilot.OUT / file.name).read_bytes(), file.name)
        with (pilot.OUT / "train.csv").open(encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            self.assertEqual(reader.fieldnames, ["prompt", "completion"])
            for record, row in zip(reader, self.train, strict=True):
                self.assertEqual(json.loads(record["prompt"].splitlines()[-1]),
                                 {k: row[k] for k in ("question", "beliefs")})
                self.assertEqual(json.loads(record["completion"]), row["expected"])

    def test_no_translation_split_and_no_id_shortcut(self):
        split_ids = []
        for rows in (self.train, self.validation):
            groups = defaultdict(dict)
            for r in rows:
                groups[r["group"]][r["kind"]] = r
            split_ids.append({name.rsplit("-", 1)[0] for name in groups})
            for name, group in groups.items():
                self.assertEqual(set(group), set(pilot.KINDS))
                self.assertEqual(len({r["question"] for r in group.values()}), 1)
                for r in group.values():
                    peer = name[:-2] + ("th" if name.endswith("en") else "en")
                    self.assertEqual(r["expected"]["answer"], groups[peer][r["kind"]]["expected"]["answer"])
                    if r["beliefs"]:
                        self.assertEqual([b["id"] for b in r["beliefs"]],
                                         [b["id"] for b in group["valid"]["beliefs"]])
                    if r["kind"] == "missing":
                        self.assertEqual(r["expected"], {"status": "STUCK", "answer": None, "steps": []})
                    else:
                        self.assertIn(r["expected"]["answer"], r["expected"]["steps"][-1]["text"])
        self.assertFalse(split_ids[0] & split_ids[1])

    def test_example_keys_and_web_merge_citations(self):
        answers = {
            "weighted_average": ("47", "49"), "shopping_total": ("216", "232"),
            "packing": ("10", "9"), "minimum": ("-19", "7"), "stack": ("16", "170"),
            "square": ("16", "8"), "penalty": ("20", "34"), "tile_cost": ("64", "32"),
            "quiz_percent": ("40", "60"),
            "merge_sort": ("[9, 17, 30, 54, 75, 99]", "[17, 30, 99, 9, 54, 75]"),
        }
        for r in self.train + self.validation:
            if r["kind"] == "missing":
                continue
            cf = r["kind"] == "counterfactual"
            if "-01-" in r["group"]:
                self.assertEqual(r["expected"]["answer"], answers[r["family"]][cf])
            if r["family"] == "merge_sort":
                self.assertEqual(len(r["expected"]["steps"]), 1 if cf else 2)

    def test_final_requires_full_pair_and_matching_parent(self):
        with TemporaryDirectory() as tmp, redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()) as out, \
                patch("app.provider.complete") as send, patch.dict(os.environ, {
                    "ADAPTION_BASE_MODEL": "gemma-4-31b-it", "ADAPTION_FINETUNED_MODEL_ID": "pilot",
                    "BASE_CHAT_URL": "http://localhost:8800/v1/chat/completions",
                    "TUNED_CHAT_URL": "http://localhost:8800/v1/chat/completions",
                }, clear=True):
            args = ["--corpus", "final"]
            cli(args + ["--dry-run"])
            report = json.loads(out.getvalue())
            self.assertEqual((report["planned_calls"], report["calls"]), (144, 0))
            self.assertEqual(report["heldout_sha256"], "35d8f77a24f1012e5995dabda6644b11f277ac7a07310abfac9ee42c14e5565f")
            for flags in (["--dry-run", "--groups", "3"], ["--dry-run", "--base-only"],
                          ["--live", "--max-calls", "144", "--out", str(Path(tmp) / "bad.json")]):
                with self.assertRaises(SystemExit):
                    cli(args + flags)
            send.assert_not_called()

    def test_raw_validation_declares_an_accessible_adaption_parent(self):
        with TemporaryDirectory() as tmp, redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()), \
                patch.dict(os.environ, {"ADAPTION_API_KEY": "dummy", "ADAPTION_BASE_MODEL": "selected"}, clear=True), \
                patch("app.provider.complete", return_value='{"status":"STUCK","steps":[],"answer":null}') as send, \
                patch("app.provider.check_hosted_access") as access:
            out = Path(tmp) / "report.json"
            args = ["--live", "--corpus", "validation", "--groups", "1", "--base-only",
                    "--max-calls", "3", "--out", str(out), "--parent-model"]
            with self.assertRaises(SystemExit):
                cli(args + ["different"])
            access.assert_not_called()
            send.assert_not_called()
            cli(args + ["selected"])
            access.assert_awaited_once_with(base_only=True)
            self.assertEqual(send.await_count, 3)
            self.assertEqual(json.loads(out.read_text(encoding="utf8"))["parent_model"], "selected")
