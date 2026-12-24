"""Offline Student SFT pilot. Writes one upload candidate and local evaluation files."""

from collections import Counter
import csv
import hashlib
import json
from random import Random
import re

if __package__:
    from . import ab_cases, check_student, final_cases, probe_behavior, sft_lessons, sft_transfer
    from .generate_dataset import DATA, KINDS, pairs, prompt, splits
    from .compare_models import score
else:
    import ab_cases, check_student, final_cases, probe_behavior, sft_lessons, sft_transfer
    from generate_dataset import DATA, KINDS, pairs, prompt, splits
    from compare_models import score


OUT = DATA / "sft_v2"
SEED = 24122602
VALIDATION = (6, 17, 28, 39)


def triplet(task, i, language, rng):
    # Both complete variants use the same slots. Replace one rule in place
    # using either complete variant as the source of an incomplete lesson.
    size = len(task.valid.work)
    if (not size-1 <= len(task.counterfactual.work) <= size
            or str(task.valid.answer) == str(task.counterfactual.answer)):
        raise ValueError(f"Bad contrast for {task.family} {i}")
    extra = "All entries were checked twice." if language == "en" else "มีการตรวจข้อมูลทุกรายการสองครั้ง"
    detail = "The exercise has a reference number." if language == "en" else "แบบฝึกหัดนี้มีเลขอ้างอิงกำกับ"
    facts = [task.distractor, extra, detail]
    rng.shuffle(facts)
    slots = size + int(rng.random() < 0.75)
    ids = [f"B{n}" for n in rng.sample(range(1, rng.choice([10, 70])), slots)]
    order = list(range(slots))
    rng.shuffle(order)
    variants = task.valid, task.counterfactual
    for kind, solution in zip(KINDS, (*variants, rng.choice(variants)), strict=True):
        statements = [rule for rule, _ in solution.work] + facts[:2]
        if kind == "missing":
            statements[rng.randrange(len(solution.work))] = facts[2]
            expected = {"status": "STUCK", "answer": None, "steps": []}
        else:
            steps = [{"text": text, "ids": [ids[j]]} for j, (_, text) in enumerate(solution.work)]
            expected = {"status": "ANSWER", "steps": steps, "answer": str(solution.answer)}
        beliefs = [{"id": ids[j], "statement": statements[j]} for j in order]
        if kind == "missing" and rng.random() < 0.08:
            beliefs = []
        yield {"group": f"sft-{task.family}-{i:02}-{language}", "family": task.family,
               "language": language, "kind": kind, "question": task.question,
               "beliefs": beliefs, "expected": expected}


def shape(question):
    return re.sub(r"-?\d+", "#", " ".join(question.casefold().split()))


def build():
    rng = Random(SEED)
    train, validation = [], []
    for i in range(1, 41):
        target = validation if i in VALIDATION else train
        for language in ("en", "th"):
            for source in (sft_lessons, sft_transfer):
                for task in source.lessons(i, language):
                    target.extend(triplet(task, i, language, rng))
    rng.shuffle(train)
    final = final_cases.cases()
    old_train, old_eval = splits()
    prior = [*old_eval, *ab_cases.cases(), *probe_behavior.cases(), {"question": check_student.QUESTION}]
    banned = {shape(r["question"]) for r in prior}
    seen = set()
    seen_questions = {r["question"] for r in old_train}
    for rows, count in ((train, 2160), (validation, 240), (final, 72)):
        questions = {r["question"] for r in rows}
        if len(questions)*3 != count or questions & seen_questions or banned.intersection(map(shape, questions)):
            raise ValueError("Repeated question or overlap with an earlier evaluation")
        seen_questions.update(questions)
        counts = Counter((r["kind"], r["language"]) for r in rows)
        if counts != {(k, lang): count//6 for k in KINDS for lang in ("en", "th")}:
            raise ValueError("Unbalanced labels or languages")
        for r in rows:
            public = prompt(r)
            if public in seen or not score(r, json.dumps(r["expected"]))["passed"]:
                raise ValueError(f"Duplicate or invalid fixture {r['group']}")
            seen.add(public)
            active = {b["id"] for b in r["beliefs"]}
            if any(step["ids"][0] not in active for step in r["expected"]["steps"]):
                raise ValueError("Unknown citation")
    if ({r["family"] for r in final} & {r["family"] for r in train + validation}
            or {shape(r["question"]) for r in final} & {shape(r["question"]) for r in train + validation}):
        raise ValueError("Final exam must use unseen families and templates")
    return train, validation, final


def write(directory=OUT):
    train, validation, final = build()
    directory.mkdir(exist_ok=True, parents=True)
    with (directory / "train.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(("prompt", "completion"))
        writer.writerows(pairs(train))
    manifest = {"seed": SEED, "origin": "synthetic", "upload_candidate": "train.csv",
                "validation_indices": VALIDATION, "files": {}}
    for name, rows in (("train.csv", train), ("validation.jsonl", validation), ("final.jsonl", final)):
        path = directory / name
        if name.endswith(".jsonl"):
            path.write_text("".join(json.dumps(r, ensure_ascii=False)+"\n" for r in rows),
                            encoding="utf-8", newline="\n")
        manifest["files"][name] = {
            "rows": len(rows), "groups": len({r["group"] for r in rows}),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "bytes": path.stat().st_size,
            "empty_stores": sum(not r["beliefs"] for r in rows),
            **{key: Counter(r[key] for r in rows) for key in ("kind", "language", "family")},
        }
    (directory / "manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=2)+"\n",
                                              encoding="utf-8", newline="\n")
    return manifest


if __name__ == "__main__":
    for name, details in write()["files"].items():
        print(name, details["rows"], details["sha256"])
