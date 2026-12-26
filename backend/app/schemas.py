"""The lesson endpoints accept no document, answer key, prediction or context."""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

Topic = Literal["average", "merge"]
Rule = Literal["equal", "weighted", "concat", "compare", "unknown"]
Color = Literal["red", "orange", "green", "yellow", "gray"]
Diagnosis = Literal["misconception", "stuck", "verified"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Teaching(StrictModel):
    topic: Topic
    # Preserve the original text so quotes can be located without fuzzy matching.
    text: str = Field(min_length=1, max_length=5000, pattern=r"\S")


class Confirmation(Teaching):
    rule: Rule
    proof: str | None = Field(default=None, max_length=1024)
    class_b_size: int | None = Field(default=None, ge=1, le=200)

    @model_validator(mode="after")
    def matches_topic(self) -> Self:
        if "class_b_size" in self.model_fields_set and (
            self.topic != "average" or self.class_b_size is None
        ):
            raise ValueError("Only an average exam accepts a class B size from 1 to 200.")
        allowed = ("equal", "weighted") if self.topic == "average" else ("concat", "compare")
        if self.rule != "unknown" and self.rule not in allowed:
            raise ValueError("Choose a rule from this lesson.")
        return self


class ActiveBelief(StrictModel):
    id: str = Field(pattern=r"^B[1-9][0-9]*$")
    statement: str = Field(min_length=1)


class Belief(ActiveBelief):
    # An explicit rule choice may have no matching span in the typed text.
    quote: str


class Interpretation(StrictModel):
    rule: Rule
    beliefs: list[Belief]
    proof: str | None = Field(default=None, max_length=1024)

    def student_input(self) -> tuple[ActiveBelief, ...]:
        return tuple(ActiveBelief(id=b.id, statement=b.statement) for b in self.beliefs)


class Step(StrictModel):
    text: str = Field(min_length=1)
    ids: list[str] = Field(min_length=1)


class Attempt(StrictModel):
    answer: str | None
    steps: list[Step]

    @model_validator(mode="after")
    def requires_evidence(self) -> Self:
        if self.answer is not None and (not self.answer.strip() or not self.steps):
            raise ValueError("A completed answer requires a cited step.")
        return self


class CheckedCase(Attempt):
    prompt: str
    expected: str
    passed: bool


class Concept(StrictModel):
    label: str
    status: Color


class ExamResult(Interpretation):
    cases: list[CheckedCase] = Field(min_length=2, max_length=2)
    nodes: list[Concept] = Field(min_length=3, max_length=3)
    blamedId: str | None
    diagnosis: Diagnosis
    feedback: str

    @model_validator(mode="after")
    def citation_lock(self) -> Self:
        active = {b.id for b in self.beliefs}
        if len(active) != len(self.beliefs):
            raise ValueError("Duplicate belief IDs.")
        failed_citations = set()
        for case in self.cases:
            cited = {bid for step in case.steps for bid in step.ids}
            if not cited <= active:
                raise ValueError("Citation outside confirmed teaching.")
            if case.passed != (case.answer == case.expected):
                raise ValueError("Result does not match the checked answer.")
            if not case.passed:
                failed_citations.update(cited)
        if self.blamedId is not None and (
            self.diagnosis != "misconception" or self.blamedId not in failed_citations
        ):
            raise ValueError("Blame requires a failed step citing a confirmed rule.")
        return self
