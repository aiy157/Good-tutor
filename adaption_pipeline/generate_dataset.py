"""Build the local SFT pairs and a disjoint, never-uploaded test split."""

from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
from random import Random
import re
import sys

if __package__:
    from .scenarios import Problem, held_out, training
else:
    from scenarios import Problem, held_out, training

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
SEED = 271226
KINDS = ("valid", "counterfactual", "missing")
sys.path.insert(0, str(ROOT.parent / "backend"))
from app.live import student_prompt


def build_group(task: Problem, index: int, rng: Random, other_fact: str) -> list[dict]:
    if task.valid.answer == task.counterfactual.answer:
        raise ValueError(f"Non-discriminating task: {task.question}")
    # Keep the same public problem, distractor, and slot ordering across variants.
    # Some examples include only relevant rules, others include a decoy.
    max_steps = max(len(task.valid.work), len(task.counterfactual.work))
    slots = rng.sample(range(1, 10), max_steps + 1)
    if index % 4 == 0:
        slots = list(range(1, max_steps + 2))
    ids = [f"B{i}" for i in slots]
    nearby, unrelated = task.distractor, other_fact
    if rng.randrange(2):
        nearby, unrelated = unrelated, nearby
    decoy = {"id": ids[-1], "statement": nearby}
    decoy_position = rng.randrange(max_steps + 1)
    records = []
    for kind in KINDS:
        solution = task.counterfactual if kind == "counterfactual" else task.valid
        beliefs = [{"id": ids[i], "statement": rule} for i, (rule, _) in enumerate(solution.work)]
        if index % 3:
            beliefs.insert(decoy_position, decoy)
        if kind == "missing":
            # Usually replace the pivotal rule in place. This keeps the same IDs
            # and count as the valid case and prevents guessing by length alone.
            if index % 5 == 0:
                beliefs.clear()
            else:
                # In a multi-step rule, remove the final operation so the
                # remaining statement still makes sense on its own.
                removed = ids[len(solution.work) - 1]
                beliefs = [dict(b, statement=unrelated) if b["id"] == removed else b for b in beliefs]
            expected = {"status": "STUCK", "answer": None, "steps": []}
        else:
            steps = [{"text": trace, "ids": [ids[i]]} for i, (_, trace) in enumerate(solution.work)]
            expected = {"status": "ANSWER", "steps": steps, "answer": str(solution.answer)}
        records.append({
            "group": f"{task.family}-{index:03}", "family": task.family, "kind": kind,
            "question": task.question, "beliefs": beliefs, "expected": expected,
        })
    return records


def prompt(row: dict) -> str:
    return student_prompt(row["question"], row["beliefs"])


def splits():
    rng = Random(SEED)
    train, test = [], []
    for n in range(1, 43):
        tasks = list(training(n, rng))
        for i, task in enumerate(tasks):
            train.extend(build_group(task, n, rng, tasks[i-1].distractor))
    # Separate seed makes the held-out corpus independent of training edits.
    rng.shuffle(train)
    rng = Random(SEED + 1)
    for n in range(1, 6):
        tasks = list(held_out(n))
        for i, task in enumerate(tasks):
            test.extend(build_group(task, n, rng, tasks[i-1].distractor))
    validate(train, test)
    return train, test


def validate(train: list, test: list):
    seen = set()
    for rows in (train, test):
        counts = Counter(r["kind"] for r in rows)
        if set(counts) != set(KINDS) or len(set(counts.values())) != 1:
            raise ValueError("Unbalanced split")
        for row in rows:
            public = prompt(row)
            if public in seen:
                raise ValueError("Duplicate prompt")
            seen.add(public)
            actual = row["expected"]
            missing = row["kind"] == "missing"
            if missing != (actual == {"status": "STUCK", "answer": None, "steps": []}):
                raise ValueError("Bad abstention label")
            if not missing and (actual["status"] != "ANSWER" or not actual["answer"] or not actual["steps"]):
                raise ValueError("Invalid answer")
            active = {b["id"] for b in row["beliefs"]}
            for step in actual["steps"]:
                if not step["text"] or not step["ids"] or not set(step["ids"]) <= active:
                    raise ValueError("Unsupported training citation")
    if len(train) < 1200:
        raise ValueError("Insufficient SFT rows")
    for identify in (lambda r: r["family"], lambda r: re.sub(r"-?\d+", "#", r["question"].lower())):
        if set(map(identify, train)) & set(map(identify, test)):
            raise ValueError("Train/test overlap")


def pairs(rows):
    for row in rows:
        yield prompt(row), json.dumps(row["expected"], ensure_ascii=False, separators=(",", ":"))


def main():
    train, test = splits()
    DATA.mkdir(exist_ok=True)
    with (DATA / "train.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["prompt", "completion"])
        writer.writerows(pairs(train))
    with (DATA / "heldout.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for row in test:
            print(json.dumps(row, ensure_ascii=False), file=f)
    metadata = {"seed": SEED, "origin": "synthetic", "format": "raw SFT", "files": {}}
    for filename, rows in (("train.csv", train), ("heldout.jsonl", test)):
        metadata["files"][filename] = {
            "sha256": hashlib.sha256((DATA / filename).read_bytes()).hexdigest(),
            "rows": len(rows),
            "groups": len({r["group"] for r in rows}),
            "classes": Counter(r["kind"] for r in rows),
            "families": Counter(r["family"] for r in rows),
        }
    output = json.dumps(metadata, indent=2, sort_keys=True)
    (DATA / "summary.json").write_text(output + "\n", encoding="utf-8", newline="\n")
    print(output)


if __name__ == "__main__":
    main()
