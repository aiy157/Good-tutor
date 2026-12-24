"""The verifier owns the paired cases, reference computations and diagnosis."""

from .schemas import Attempt, CheckedCase, Color, Concept, Diagnosis, ExamResult, Interpretation, Topic
from .student import Classes, Lists, play


LESSONS = {
    "average": (Classes(10, 80, 10, 60), Classes(10, 80, 30, 60)),
    "merge": (Lists((1, 2), (3, 4)), Lists((1, 4), (2, 3))),
}
LABELS = {
    "average": ("Class averages", "Group size", "Combined mean"),
    "merge": ("Sorted inputs", "Compare heads", "Merged list"),
}
FEEDBACK = {
    "average": {
        "misconception": "Dividing by two gives both classes equal influence. Should they count equally when their sizes differ?",
        "stuck": "I need a complete rule for combining the class averages. How should I use the two groups?",
        "verified": "The rule counted each student equally in both cases.",
    },
    "merge": {
        "misconception": "Putting the left list first worked when the ranges were separate. Which item belongs after 1 this time?",
        "stuck": "I need a rule for picking the next item and finishing the list.",
        "verified": "The rule kept the result in order even when the values overlapped.",
    },
}


def reference(case: Classes | Lists) -> str:
    if isinstance(case, Classes):
        total = sum(size * mean for size, mean in (
            (case.size_a, case.mean_a), (case.size_b, case.mean_b)
        ))
        return f"{total / (case.size_a + case.size_b):g}"
    return str(sorted(case.left + case.right))


def evaluate(topic: Topic, teaching: Interpretation) -> ExamResult:
    beliefs = teaching.student_input()
    cases = []
    for question in LESSONS[topic]:
        attempt = play(question, beliefs) if beliefs else Attempt(answer=None, steps=[])
        expected = reference(question)
        cases.append(CheckedCase(
            prompt=question.prompt, answer=attempt.answer, steps=attempt.steps,
            expected=expected, passed=attempt.answer == expected,
        ))

    diagnosis: Diagnosis
    colors: tuple[Color, Color, Color]
    blamed = None
    if all(case.passed for case in cases):
        diagnosis = "verified"
        colors = ("green", "green", "green")
    elif all(case.answer is None for case in cases):
        diagnosis = "stuck"
        colors = ("yellow" if beliefs else "gray", "orange", "gray")
    elif cases[0].passed and teaching.rule in ("equal", "concat"):
        # Only these two reviewed counterexamples establish a specific cause.
        # On these cases the last failed operation is halve or concatenate.
        diagnosis = "misconception"
        blamed = cases[1].steps[-1].ids[0]
        colors = ("green", "red", "yellow")
    else:
        # A changed fixture or engine error cannot be attributed to the learner.
        raise ValueError("No reviewed diagnosis for these attempts.")

    return ExamResult(
        rule=teaching.rule,
        beliefs=teaching.beliefs,
        cases=cases,
        nodes=[Concept(label=name, status=color) for name, color in zip(LABELS[topic], colors)],
        blamedId=blamed,
        diagnosis=diagnosis,
        feedback=FEEDBACK[topic][diagnosis],
    )
