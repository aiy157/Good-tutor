"""Offline integrity checks. Do not use reserved examples as development prompts."""

from collections import Counter
import json
import re
import unittest

if __package__:
    from .ab_cases import cases as previous_cases
    from .compare_models import score
    from .final_cases import cases
    from .generate_dataset import prompt, splits
else:
    from ab_cases import cases as previous_cases
    from compare_models import score
    from final_cases import cases
    from generate_dataset import prompt, splits


FAMILIES = {"midpoint", "box_edges", "mass", "compass", "inclusive_days", "geometric_term"}


def independent_results(row):
    """Recompute intermediate and final results from the learner-visible question."""
    family = row["family"]
    numbers = tuple(map(int, re.findall(r"\d+", row["question"])))
    if family == "compass":
        heading = re.findall(r"\b[NESW]\b", row["question"])[0]
        turns = {"N": ("E", "W"), "E": ("S", "N"), "S": ("W", "E"), "W": ("N", "S")}
        clockwise, reverse = turns[heading]
        return heading, [clockwise], [reverse]
    if family == "mass":
        kg, = numbers
        return numbers, [kg * 10**3], [kg * 10**2]
    if family == "box_edges":
        x, y, z = numbers
        subtotal = sum(numbers)
        true_length = 2 * (2 * (x + y)) + 4 * z
        return numbers, [subtotal, true_length], [subtotal, true_length - subtotal]
    a, b = numbers
    if family == "midpoint":
        total = sum(numbers)
        if total % 6:
            raise AssertionError("Non-integer coordinate in fixture")
        return numbers, [total, a + (b - a) // 2], [total, total // 3]
    if family == "inclusive_days":
        gap = len(range(a, b))
        return numbers, [gap, len(range(a, b + 1))], [gap, len(range(a + 1, b))]
    if family == "geometric_term":
        return numbers, [a * b, a * b**2], [a * b, (a + 1) * b]
    raise AssertionError("Unexpected family")


class FinalCasesTests(unittest.TestCase):
    def test_balance_isolation_and_prompt_boundary(self):
        rows = cases()
        self.assertTrue(rows == cases())
        self.assertEqual(len({row["group"] for row in rows}), 24)
        self.assertEqual(len({prompt(row) for row in rows}), 72)
        self.assertEqual(Counter((r["family"], r["language"], r["kind"]) for r in rows),
                         {(family, language, kind): 2 for family in FAMILIES
                          for language in ("en", "th") for kind in ("valid", "counterfactual", "missing")})
        train, heldout = splits()
        earlier = train + heldout + previous_cases()
        for field in ("family", "group", "question"):
            self.assertTrue({r[field] for r in earlier}.isdisjoint(r[field] for r in rows))
        patterns = {re.sub(r"-?\d+", "#", r["question"].casefold()) for r in earlier}
        for row in rows:
            self.assertFalse(re.sub(r"-?\d+", "#", row["question"].casefold()) in patterns)
            public = json.loads(prompt(row).splitlines()[-1])
            self.assertTrue(public == {k: row[k] for k in ("question", "beliefs")})
            self.assertTrue(all(set(b) == {"id", "statement"} for b in row["beliefs"]))
            for text in [row["question"]] + [b["statement"] for b in row["beliefs"]]:
                self.assertEqual(bool(re.search("[ก-๙]", text)), row["language"] == "th")

    def test_matched_triplets_and_independent_results(self):
        rows = cases()
        inputs, partial = set(), set()
        for start in range(0, len(rows), 3):
            triplet = rows[start:start + 3]
            valid, alternate, missing = triplet
            self.assertEqual([r["kind"] for r in triplet], ["valid", "counterfactual", "missing"])
            for field in ("group", "family", "language", "question"):
                self.assertEqual(len({r[field] for r in triplet}), 1)
            ordered_ids = [tuple(b["id"] for b in r["beliefs"]) for r in triplet]
            self.assertEqual(len(set(ordered_ids)), 1)
            ids = ordered_ids[0]
            self.assertEqual(len(ids), len(set(ids)))
            data, normal, changed = independent_results(valid)
            inputs.add((valid["family"], data))
            self.assertTrue(normal[-1] != changed[-1])
            self.assertEqual(len(ids), len(normal) + 1)
            if len(normal) > 1:
                partial.add(valid["family"])
            for row, results in ((valid, normal), (alternate, changed)):
                expected = row["expected"]
                self.assertEqual(expected["status"], "ANSWER")
                self.assertTrue(expected["answer"] == str(results[-1]))
                steps = expected["steps"]
                self.assertTrue([s["text"].rsplit(" = ", 1)[-1] for s in steps] == list(map(str, results)))
                self.assertTrue(all(len(s["ids"]) == 1 and s["ids"][0] in ids for s in steps))
                self.assertEqual(len({s["ids"][0] for s in steps}), len(results))
            self.assertEqual([s["ids"] for s in valid["expected"]["steps"]],
                             [s["ids"] for s in alternate["expected"]["steps"]])
            pivot = valid["expected"]["steps"][-1]["ids"]
            differing = [a["id"] for a, b, c in zip(*(r["beliefs"] for r in triplet))
                         if len({a["statement"], b["statement"], c["statement"]}) == 3]
            self.assertEqual(differing, pivot)
            for row in triplet:
                edits = [a["id"] for a, b in zip(valid["beliefs"], row["beliefs"]) if a != b]
                self.assertEqual(edits, [] if row is valid else pivot)
                self.assertEqual(len({b["statement"] for b in row["beliefs"]}), len(ids))
                self.assertTrue(score(row, json.dumps(row["expected"]))["passed"])
            self.assertTrue(missing["expected"] == {"status": "STUCK", "answer": None, "steps": []})
        self.assertEqual(len(inputs), 24)
        self.assertEqual(len(partial), 4)
