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


class ChallengeClasses(Classes):
    @property
    def prompt(self) -> str:
        return super().prompt + " Round the final answer to two decimal places if needed, rounding ties up."


def questions(topic: Topic, class_b_size: int | None = None):
    """Only Class B's size can vary. Never mutate the shared lesson fixtures."""
    if class_b_size is None:
        return LESSONS[topic]
    if topic != "average" or type(class_b_size) is not int or not 1 <= class_b_size <= 200:
        raise ValueError("Invalid challenge.")
    first, second = LESSONS["average"]
    if class_b_size == second.size_b:
        return first, second
    if class_b_size == first.size_b:
        return first, first
    return first, ChallengeClasses(first.size_a, first.mean_a, class_b_size, first.mean_b)


def reference(case: Classes | Lists) -> str:
    if isinstance(case, Classes):
        total = sum(size * mean for size, mean in (
            (case.size_a, case.mean_a), (case.size_b, case.mean_b)
        ))
        # Round from the exact integer ratio, independent of Student replay.
        count = case.size_a + case.size_b
        hundredths, remainder = divmod(abs(total) * 100, count)
        if remainder * 2 >= count:
            hundredths += 1
        whole, fraction = divmod(hundredths, 100)
        sign = "-" if total < 0 and hundredths else ""
        return f"{sign}{whole}.{fraction:02d}".rstrip("0").rstrip(".")
    return str(sorted(case.left + case.right))


def evaluate(topic: Topic, teaching: Interpretation, class_b_size: int | None = None) -> ExamResult:
    beliefs = teaching.student_input()
    cases = []
    for question in questions(topic, class_b_size):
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
        # Only these two reviewed operations establish a specific cause.
        # On these cases the last failed operation is halve or concatenate.
        diagnosis = "misconception"
        blamed = cases[1].steps[-1].ids[0]
        colors = ("green", "red", "yellow")
    else:
        # A changed fixture or engine error cannot be attributed to the learner.
        raise ValueError("No reviewed diagnosis for these attempts.")

    feedback = FEEDBACK[topic][diagnosis]
    if class_b_size == 10 and diagnosis == "verified":
        # Matching duplicate cases cannot establish that group size was understood.
        colors = ("green", "gray", "green")
        feedback = "Both classes have 10 students. Both rules agree here. Try a different size to tell them apart."

    return ExamResult(
        rule=teaching.rule,
        beliefs=teaching.beliefs,
        cases=cases,
        nodes=[Concept(label=name, status=color) for name, color in zip(LABELS[topic], colors)],
        blamedId=blamed,
        diagnosis=diagnosis,
        feedback=feedback,
    )
