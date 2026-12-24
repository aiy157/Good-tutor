"""Offline checks against independently tabulated answers for all 32 new groups."""
from collections import Counter
import json
import re
import unittest

if __package__:
    from .ab_cases import cases
    from .compare_models import score
    from .generate_dataset import prompt, splits
else:
    from ab_cases import cases
    from compare_models import score
    from generate_dataset import prompt, splits


KEYS = {
    "range": [(28, 44), (36, 54), (35, 59), (42, 64)],
    "product": [(91, 20), (90, 21), (136, 25), (99, 20)],
    "perimeter": [(28, 21), (52, 39), (44, 33), (68, 51)],
    "absolute": [(12, 144), (19, 361), (15, 225), (21, 441)],
    "trapezoid": [(72, 48), (72, 48), (60, 40), (108, 72)],
    "cube_surface": [(150, 125), (486, 405), (294, 245), (726, 605)],
    "weighted_average": [(78, 76), (80, 77), (76, 70), (76, 74)],
    "merge_sort": [
        ([11, 19, 29, 37, 41, 53], [11, 37, 53, 19, 29, 41]),
        ([12, 22, 45, 55, 78, 87], [22, 45, 87, 12, 55, 78]),
        ([24, 32, 36, 47, 62, 74], [32, 47, 62, 24, 36, 74]),
        ([15, 17, 33, 63, 79, 86], [15, 33, 79, 17, 63, 86]),
    ],
}


class ABSuiteTests(unittest.TestCase):
    def test_fresh_inputs_balanced_and_blind(self):
        rows = cases()
        self.assertEqual(cases(), rows)
        self.assertEqual(len({prompt(row) for row in rows}), 96)
        self.assertEqual(len({r["group"] for r in rows}), 32)
        self.assertEqual(Counter((r["family"], r["language"]) for r in rows),
                         {(f, lang): 6 for f in KEYS for lang in ("th", "en")})
        existing = {r["question"] for split in splits() for r in split}
        self.assertTrue(existing.isdisjoint(r["question"] for r in rows))
        for row in rows:
            public = json.loads(prompt(row).splitlines()[-1])
            self.assertEqual(public, {field: row[field] for field in ("question", "beliefs")})
            for text in [row["question"]] + [b["statement"] for b in row["beliefs"]]:
                self.assertEqual(bool(re.search("[ก-๙]", text)), row["language"] == "th")

    def test_triplets_and_keys(self):
        items = cases()
        partial = 0
        for start in range(0, len(items), 3):
            triplet = items[start:start+3]
            valid, changed, missing = triplet
            self.assertEqual([r["kind"] for r in triplet], ["valid", "counterfactual", "missing"])
            self.assertEqual(len({r["question"] for r in triplet}), 1)
            self.assertEqual(len({tuple(b["id"] for b in r["beliefs"]) for r in triplet}), 1)
            index = int(valid["group"].split("-")[-1]) - 1
            pair = KEYS[valid["family"]][index]
            self.assertNotEqual(*pair)
            self.assertEqual([r["expected"]["answer"] for r in triplet], [*map(str, pair), None])
            for row in triplet:
                self.assertTrue(score(row, json.dumps(row["expected"]))["passed"])
                ids = [b["id"] for b in row["beliefs"]]
                self.assertEqual(len(set(ids)), len(ids))
                for step in row["expected"]["steps"]:
                    self.assertIn(step["ids"][0], ids)
            removed = [a["id"] for a, b in zip(valid["beliefs"], missing["beliefs"]) if a != b]
            self.assertEqual(removed, valid["expected"]["steps"][-1]["ids"])
            partial += len(valid["expected"]["steps"]) > 1
        self.assertEqual(partial, 12)
