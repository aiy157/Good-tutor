"""Offline review page tests with a synthetic journal."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest

if __package__:
    from .ab_report import main, trial
else:
    from ab_report import main, trial


class ABReportTests(unittest.TestCase):
    def test_report_escapes_responses_and_excludes_unfinished_groups(self):
        rows, jobs, header = trial.prepare()
        expected = {(r["group"], r["kind"]): json.dumps(r["expected"]) for r in rows}
        records = [json.dumps(header)]
        for key, _ in jobs:
            raw = expected[key["group"], key["kind"]]
            if key["group"] == rows[0]["group"] and key["arm"] == "base" and key["kind"] == "valid":
                raw = "<script>alert('untrusted')</script>"
            records.append(json.dumps({**key, "raw": raw}))
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.jsonl"
            out = Path(tmp) / "fixture.html"
            args = [str(path), "--out", str(out)]
            path.write_text("\n".join(records[:-1]), encoding="utf-8")
            with self.assertRaises(ValueError):
                main(args)
            self.assertFalse(out.exists())
            path.write_text("\n".join(records), encoding="utf-8")
            main(args)
            page = out.read_text(encoding="utf-8")
            self.assertNotIn("<script>", page)
            self.assertEqual(page.count("&lt;script&gt;"), 2)
            self.assertEqual(page.count('<details class="win">'), 1)
            self.assertEqual(page.count('<details class="same">'), 31)
            self.assertEqual(page.count("<pre>"), len(jobs) + 2)
            with self.assertRaises(FileExistsError):
                main(args)
