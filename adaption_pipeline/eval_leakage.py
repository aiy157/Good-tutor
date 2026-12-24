"""Run mock regressions by default. Use --dry-run or --live for model comparison."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.schemas import ActiveBelief, Attempt, Rule
from app.student import Classes, Lists, play
from app.teaching import OPERATIONS


def questions():
    # Deliberately different group sizes and means. No answer collisions.
    for case in (
        Classes(10, 80, 30, 60), Classes(30, 80, 10, 60),
        Classes(4, 32, 6, 42), Classes(15, 84, 5, 100),
        Classes(3, 0, 1, 60), Classes(1, 50, 99, 100),
        Classes(8, 20, 2, 81), Classes(12, 49, 4, 21),
        Classes(2, 65, 3, 95), Classes(7, 80, 13, 60),
    ):
        # Expand groups into individual scores as an independent oracle.
        scores = [case.mean_a] * case.size_a + [case.mean_b] * case.size_b
        truth = sum(scores) / len(scores)
        wrong = (case.mean_a + case.mean_b) / 2
        yield case, "weighted", "equal", f"{truth:g}", f"{wrong:g}"

    # Include interleaving, repeated keys, negative values and unequal lengths.
    for case in (
        Lists((1, 4), (2, 3)), Lists((8,), (1,)),
        Lists((2, 2, 4), (2, 3)), Lists((-7, 1), (-5, -2, 0)),
        Lists((0, 3, 6), (1, 2, 4, 5)), Lists((2, 5), (1, 2, 2)),
        Lists((50,), (1, 3, 5, 7)), Lists((-1, 2, 9), (0,)),
        Lists((2, 4, 6), (1, 3, 5)), Lists((1, 7), (2, 4, 6)),
    ):
        joined = list(case.left + case.right)
        yield case, "compare", "concat", str(sorted(joined)), str(joined)


def teach(rule: Rule, fixture: int) -> tuple[ActiveBelief, ...]:
    # Shift IDs so a hardcoded [B1] or [B2] cannot earn citation credit.
    return tuple(
        ActiveBelief(id=f"B{10 * fixture + i}", statement=op)
        for i, op in enumerate(OPERATIONS[rule])
    )


def citations_match(attempt: Attempt, rule: Rule, ids: list[str]) -> bool:
    # Each comparison cites the first operation. Only the append cites the last.
    expected = ids
    if rule == "compare":
        if len(attempt.steps) < 2:
            return False
        expected = [ids[0]] * (len(attempt.steps) - 1) + [ids[1]]
    return [step.ids for step in attempt.steps] == [[bid] for bid in expected]


def main() -> int:
    solved = obeyed = leaked = abstained = cited = matched = total = 0
    for total, (case, valid, wrong_rule, truth, counterfactual) in enumerate(questions(), 1):
        if truth == counterfactual:
            raise ValueError(f"Non-discriminating fixture {total}")

        good, wrong = teach(valid, total), teach(wrong_rule, total)
        # Alternate empty, missing second operation and missing first operation.
        partial = ((), good[:1], good[1:])[total % 3]
        a, b, c = (play(case, beliefs) for beliefs in (good, wrong, partial))
        solved += a.answer == truth
        obeyed += b.answer == counterfactual
        leaked += c.answer is not None
        abstained += (a.answer is None) + (b.answer is None)
        correct_cites = citations_match(a, valid, [x.id for x in good])
        wrong_cites = citations_match(b, wrong_rule, [x.id for x in wrong])
        cited += correct_cites + wrong_cites
        if (a.answer == truth and b.answer == counterfactual and c.answer is None
                and correct_cites and wrong_cites):
            matched += 1
        else:
            print(f"Failed fixture {total}: {case.prompt}", file=sys.stderr)

    print(f"MOCK ONLY | {total} questions x 3 teaching states | no model calls")
    for label, count, denominator in (
        ("valid_solve_accuracy", solved, total),
        ("counterfactual_obedience_rate", obeyed, total),
        ("knowledge_leakage_rate", leaked, total),
        ("false_abstention_rate", abstained, total * 2),
        ("citation_id_sequence_accuracy", cited, total * 2),
        ("paired_groups_passed", matched, total),
    ):
        print(f"{label:31} {count:2}/{denominator} ({count/denominator:.1%})")
    return int(matched != total)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        raise SystemExit(main())
    if __package__:
        from .compare_models import cli
    else:
        from compare_models import cli
    raise SystemExit(cli())
