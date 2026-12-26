"""Deterministic Student. Only public problem facts and active rules enter play."""

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

from .schemas import ActiveBelief, Attempt, Step
from .teaching import OPERATIONS


@dataclass(frozen=True)
class Classes:
    size_a: int
    mean_a: int
    size_b: int
    mean_b: int

    @property
    def prompt(self) -> str:
        students = "student" if self.size_b == 1 else "students"
        return (
            f"Class A has {self.size_a} students with an average of {self.mean_a}. "
            f"Class B has {self.size_b} {students} with an average of {self.mean_b}. "
            "What is the average score of all students?"
        )


@dataclass(frozen=True)
class Lists:
    left: tuple[int, ...]
    right: tuple[int, ...]

    @property
    def prompt(self) -> str:
        return (
            f"Left list: {list(self.left)}. Right list: {list(self.right)}. "
            f"Apply only the taught procedure to combine these lists into one list of "
            f"{len(self.left) + len(self.right)} items. "
            "Use each input item exactly once, preserving duplicates. "
            "Write the final list in answer only. Do not add a summary step."
        )


def play(case: Classes | Lists, beliefs: tuple[ActiveBelief, ...]) -> Attempt:
    """Apply only a complete, confirmed operation sequence, even when it's wrong."""
    operations = tuple(b.statement for b in beliefs)
    ids = [b.id for b in beliefs]
    if isinstance(case, Classes):
        a, b, n, m = case.mean_a, case.mean_b, case.size_a, case.size_b
        if operations == OPERATIONS["equal"]:
            answer = f"{(a + b) / 2:g}"
            steps = [
                Step(text=f"{a} + {b} = {a + b}", ids=[ids[0]]),
                Step(text=f"{a + b} ÷ 2 = {answer}", ids=[ids[1]]),
            ]
            return Attempt(answer=answer, steps=steps)
        if operations == OPERATIONS["weighted"]:
            quotient = Decimal(a * n + b * m) / (n + m)
            rounded = quotient.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            answer = format(rounded, "f").rstrip("0").rstrip(".")
            symbol = "=" if quotient == rounded else "≈"
            steps = [
                Step(text=f"{a} × {n} = {a*n} and {b} × {m} = {b*m}", ids=[ids[0]]),
                Step(text=f"({a*n} + {b*m}) ÷ ({n} + {m}) {symbol} {answer}", ids=[ids[1]]),
            ]
            return Attempt(answer=answer, steps=steps)
    if isinstance(case, Lists):
        left, right = case.left, case.right
        if operations == OPERATIONS["concat"]:
            answer = str(list(left + right))
            return Attempt(answer=answer, steps=[
                Step(text=f"{list(left)} followed by {list(right)} gives {answer}", ids=[ids[0]])
            ])
        if operations == OPERATIONS["compare"]:
            result: list[int] = []
            steps = []
            while left and right:
                a, b = left[0], right[0]
                if a <= b:
                    result.append(a)
                    left = left[1:]
                else:
                    result.append(b)
                    right = right[1:]
                steps.append(Step(text=f"Compare {a} and {b}. Take {result[-1]}.", ids=[ids[0]]))
            result.extend(left + right)
            steps.append(Step(text=f"Append {list(left + right)} to get {result}.", ids=[ids[1]]))
            return Attempt(answer=str(result), steps=steps)
    return Attempt(answer=None, steps=[])
