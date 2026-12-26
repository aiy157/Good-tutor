"""Extend the frozen bilingual training split for text Gemma without resplitting."""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
from random import Random

if __package__:
    from . import prepare_sft as pilot
else:
    import prepare_sft as pilot

SEED = 27122601
PER_FAMILY = 180
OUTPUT = Path(__file__).resolve().parents[1] / ".test-output" / "gemma-sft"


def build():
    train, validation, final = pilot.build()
    frozen = json.loads((pilot.OUT / "manifest.json").read_bytes())
    for name, meta in frozen["files"].items():
        if hashlib.sha256((pilot.OUT / name).read_bytes()).hexdigest() != meta["sha256"]:
            raise ValueError("Frozen split changed: " + name)
    with (pilot.OUT / "train.csv").open(encoding="utf-8", newline="") as stream:
        data = csv.reader(stream)
        if next(data) != ["prompt", "completion"] or list(map(tuple, data)) != list(pilot.pairs(train)):
            raise ValueError("The original train rows changed")

    rng = Random(SEED)
    seen = {row["question"] for row in train + validation + final}
    old_train, old_eval = pilot.splits()
    seen.update(row["question"] for row in old_train)
    forbidden = {pilot.shape(row["question"]) for row in [
        *old_eval, *pilot.ab_cases.cases(), *pilot.probe_behavior.cases(), *final,
        {"question": pilot.check_student.QUESTION},
    ]}
    counts = Counter(row["family"] for row in train if row["kind"] == "valid" and row["language"] == "en")
    if len(counts) != 10:
        raise ValueError("Training families changed")
    for index in range(41, 1001):
        if min(counts.values()) == PER_FAMILY:
            break
        for source in (pilot.sft_lessons, pilot.sft_transfer):
            for en, th in zip(source.lessons(index, "en"), source.lessons(index, "th"), strict=True):
                if en.family != th.family:
                    raise ValueError("Translation mismatch")
                if counts[en.family] >= PER_FAMILY or any(task.question in seen for task in (en, th)):
                    continue
                for task, lang in ((en, "en"), (th, "th")):
                    if pilot.shape(task.question) in forbidden:
                        raise ValueError("Held-out template overlap")
                    seen.add(task.question)
                    train.extend(pilot.triplet(task, index, lang, rng))
                counts[en.family] += 1
    if set(counts.values()) != {PER_FAMILY} or len(train) != 10800:
        raise ValueError("Missing family or translation")
    rng.shuffle(train)
    prompts = set()
    for row in train:
        message = pilot.prompt(row)
        if message in prompts or not pilot.score(row, json.dumps(row["expected"]))["passed"]:
            raise ValueError("Duplicate or invalid response")
        prompts.add(message)
        ids = {item["id"] for item in row["beliefs"]}
        if any(set(step["ids"]) - ids for step in row["expected"]["steps"]):
            raise ValueError("Citation outside active teaching")
    return train


def export(directory=OUTPUT):
    train = build()
    directory.mkdir(exist_ok=True, parents=True)
    path = directory / "train.csv"
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("prompt", "completion"))
        writer.writerows(pilot.pairs(train))
    summary = {
        "seed": SEED, "origin": "synthetic", "rows": len(train),
        "unique_questions": len({row["question"] for row in train}),
        **{key: Counter(row[key] for row in train) for key in ("language", "kind", "family")},
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "bytes": path.stat().st_size,
    }
    (directory / "manifest.json").write_text(json.dumps(summary, sort_keys=True, indent=2)+"\n", encoding="utf8")
    return summary


if __name__ == "__main__":
    print(json.dumps(export()))
