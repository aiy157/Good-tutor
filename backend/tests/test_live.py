"""In-process provider doubles only. No account, model or credential required."""

import json
import unittest
from unittest.mock import AsyncMock, patch

from backend.app.live import PreviewError, _checked_case, exam_live, interpret_live, student_prompt
from backend.app.schemas import Confirmation, Teaching


EQUAL = Confirmation(topic="average", text="Add both averages and divide by two.", rule="equal")
WEIGHTED = Confirmation(
    topic="average", text="Multiply each mean by its group size and divide by total students.",
    rule="weighted",
)
STUCK = json.dumps({"status": "STUCK", "answer": None, "steps": []})
REVIEW = json.dumps({"faithful": True, "feedback": "Check how the groups differ."})


def answer(result, *steps):
    return json.dumps({
        "status": "ANSWER", "answer": result,
        "steps": [{"text": text, "ids": [bid]} for bid, text in steps],
    })


HALVE = answer("70", ("B1", "Sum 80 and 60 to get 140."), ("B2", "Half of 140 is 70."))


class LiveTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.provider = AsyncMock()
        self.patch = patch("backend.app.live.complete", self.provider)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    async def preview(self, choice, quotes=(), suggested=None):
        self.provider.return_value = json.dumps({
            "rule": suggested or choice.rule, "quotes": quotes,
        })
        result = await interpret_live(Teaching(topic=choice.topic, text=choice.text))
        self.assertEqual(self.provider.await_count, 1)
        self.provider.reset_mock()
        return choice.model_copy(update={"proof": result.proof})

    async def test_compound_operation_preserves_verbatim_span(self):
        for topic, rule, parts, expected in (
            ("average", "weighted", ["Multiply the means", "Add the totals", "divide by headcount"],
             ["Multiply the means", "Add the totals and divide by headcount"]),
            ("merge", "compare", ["Compare front values", "take the smaller", "Copy the rest"],
             ["Compare front values, take the smaller", "Copy the rest"]),
        ):
            teaching = Teaching(topic=topic, text=". ".join(expected) + ".")
            self.provider.return_value = json.dumps({"rule": rule, "quotes": parts})
            preview = await interpret_live(teaching)
            self.assertEqual([b.quote for b in preview.beliefs], expected)
            self.assertEqual(len(preview.student_input()), 2)

    async def test_compound_quote_rejects_negation_and_reordered_fragments(self):
        parts = ["Multiply means", "Add totals", "divide by headcount"]
        for text in ("Multiply means. Add totals but never divide by headcount.",
                     "Multiply means. First divide by headcount. Add totals.",
                     "Multiply means. Add totals and divide by headcount. Add totals."):
            self.provider.return_value = json.dumps({"rule": "weighted", "quotes": parts})
            with self.assertRaises(ValueError):
                await interpret_live(Teaching(topic="average", text=text))

    async def test_preview_binds_exact_text_topic_and_rule_spans(self):
        confirmed = await self.preview(EQUAL, ["Add both", "divide by two"])
        for update in (
            {"proof": None}, {"proof": confirmed.proof + "a"},
            {"proof": confirmed.proof.replace("equal", "weighted")},
            {"proof": "☀"}, {"text": EQUAL.text + " "}, {"topic": "merge", "rule": "concat"},
        ):
            with self.subTest(update=update), self.assertRaises(PreviewError):
                await exam_live(confirmed.model_copy(update=update))
        with patch("backend.app.live._PREVIEW_TTL", 0), self.assertRaises(PreviewError):
            await exam_live(confirmed)
        with patch("backend.app.live._PREVIEW_KEY", b"new-worker"), self.assertRaises(PreviewError):
            await exam_live(confirmed)
        self.provider.assert_not_awaited()

    async def test_same_lesson_concurrent_previews_retain_their_own_quotes(self):
        first = await self.preview(EQUAL, ["Add both", "divide by two"])
        second = await self.preview(EQUAL, ["Add both averages", "and divide by two."])
        self.provider.side_effect = [HALVE, HALVE, REVIEW] * 2
        result2 = await exam_live(second)
        result1 = await exam_live(first)
        self.assertEqual(result2.beliefs[-1].quote, "and divide by two.")
        self.assertEqual(result1.beliefs[-1].quote, "divide by two")
        self.assertEqual(self.provider.await_count, 6)

    def test_prompt_excludes_private_fields(self):
        belief = {"id": "B9", "statement": "Use both groups.", "reference": "PRIVATE",
                  "quote": "PRIVATE", "prediction": "PRIVATE", "expected": "PRIVATE"}
        prompt = student_prompt("Question", [belief])
        self.assertNotIn("PRIVATE", prompt)
        self.assertEqual(json.loads(prompt.splitlines()[-1]), {
            "question": "Question", "beliefs": [{"id": "B9", "statement": "Use both groups."}],
        })
        with self.assertRaises(ValueError):
            student_prompt("Question", [belief, belief])

    async def test_literal_extraction(self):
        explanation = Teaching(topic="average", text="เอาคะแนนมาบวกกัน หารสอง")
        self.provider.return_value = json.dumps({"rule": "equal", "quotes": ["เอาคะแนนมาบวกกัน", "หารสอง"]})
        result = await interpret_live(explanation)
        self.assertEqual(result.rule, "equal")
        self.assertEqual(result.beliefs[1].quote, "หารสอง")
        self.assertEqual(self.provider.await_args.kwargs.get("target", "base"), "base")

    async def test_reject_invented_spans_and_invalid_rules(self):
        teaching = Teaching(topic=EQUAL.topic, text=EQUAL.text)
        for extraction in (
            {"rule": "equal", "quotes": ["e", "divide by two"]},
            {"rule": "weighted", "quotes": ["Add", "divide by the number of students"]},
            {"rule": "equal", "quotes": ["Add"]},
            {"rule": "concat", "quotes": ["Add"]},
            {"rule": "unknown", "quotes": ["Add"]},
            {"rule": "equal", "quotes": ["", "two"]},
        ):
            with self.subTest(extraction=extraction), self.assertRaises(ValueError):
                self.provider.return_value = json.dumps(extraction)
                await interpret_live(teaching)
        self.provider.return_value = '{"rule":"unknown","quotes":[]}'
        self.assertEqual((await interpret_live(teaching)).beliefs, [])

    async def test_counterfactual_answer_and_original_steps_survive(self):
        choice = await self.preview(EQUAL, ["Add both", "divide by two"])
        self.provider.side_effect = [HALVE, HALVE, REVIEW]
        result = await exam_live(choice)
        self.assertEqual(result.diagnosis, "misconception")
        self.assertEqual(result.blamedId, "B2")
        self.assertEqual(result.cases[1].answer, "70")
        self.assertEqual(result.cases[1].expected, "65")
        self.assertEqual(result.cases[1].steps[-1].text, "Half of 140 is 70.")
        self.assertEqual(result.feedback, "Check how the groups differ.")
        calls = self.provider.await_args_list
        self.assertEqual([c.kwargs.get("target", "base") for c in calls], ["student", "student", "base"])
        for index, call in enumerate(calls[:2]):
            question = json.loads(call.args[0].splitlines()[-1])
            self.assertEqual(question["question"], result.cases[index].prompt)
            self.assertNotIn("expected", question)
            self.assertNotIn("65", call.args[0])
        grader = json.loads(calls[-1].args[0].splitlines()[-1])
        self.assertEqual(set(grader["cases"][1]), {"inputs", "steps", "answer"})
        self.assertEqual(grader["cases"][1]["inputs"]["size_b"], 30)
        self.assertNotIn("65", calls[-1].args[0])

    async def test_grader_cannot_invent_a_new_reference_in_feedback(self):
        choice = await self.preview(EQUAL, ["Add both", "divide by two"])
        self.provider.side_effect = [
            HALVE, HALVE, json.dumps({"faithful": True, "feedback": "The correct average should be 68."}),
        ]
        result = await exam_live(choice)
        self.assertNotIn("68", result.feedback)
        self.assertEqual(result.cases[1].expected, "65")
        self.assertIn(result.feedback, self.provider.await_args.kwargs["schema"]["properties"]["feedback"]["enum"])

    async def test_verified_answers_follow_teaching(self):
        choice = await self.preview(WEIGHTED, ["Multiply each mean", "divide by total students"])
        self.provider.side_effect = [
            answer("70.00", ("B1", "800 and 600"), ("B2", "1400 / 20")),
            answer("65", ("B1", "800"), ("B1", "1800"), ("B2", "2600 / 40")),
            REVIEW,
        ]
        result = await exam_live(choice)
        self.assertEqual(result.diagnosis, "verified")
        self.assertTrue(all(case.passed for case in result.cases))
        self.assertEqual(len(result.cases[1].steps), 3)

    async def test_merge_keeps_wrong_order_and_uses_learner_override(self):
        choice = Confirmation(
            topic="merge", text="Compare heads, take the smaller, append the rest.", rule="concat",
        )
        choice = await self.preview(choice, ["Compare heads", "append the rest"], "compare")
        self.provider.side_effect = [
            answer("[1,2,3,4]", ("B1", "Append the right list.")),
            answer("[1,4,2,3]", ("B1", "Put 1, 4 before 2, 3.")),
            REVIEW,
        ]
        result = await exam_live(choice)
        self.assertEqual(result.diagnosis, "misconception")
        self.assertEqual(result.cases[1].answer, "[1, 4, 2, 3]")
        self.assertEqual(result.beliefs[0].quote, "")

    async def test_merge_compare(self):
        choice = Confirmation(
            topic="merge", text="Compare heads, take the smaller, append the rest.", rule="compare",
        )
        choice = await self.preview(choice, ["Compare heads", "append the rest"])
        self.provider.side_effect = [
            answer("[1,2,3,4]", ("B1", "Pick 1, then 2."), ("B2", "Add 3, 4.")),
            answer("[1,2,3,4]", ("B1", "Pick 1, 2, 3."), ("B2", "Add 4.")),
            REVIEW,
        ]
        self.assertEqual((await exam_live(choice)).diagnosis, "verified")

    async def test_unsupported_rule_requires_abstention(self):
        choice = Confirmation(topic="merge", text="I forgot the next step.", rule="unknown")
        choice = await self.preview(choice)
        result = await exam_live(choice)
        self.assertEqual(result.diagnosis, "stuck")
        self.assertIsNone(result.blamedId)
        self.provider.assert_not_awaited()
        self.assertTrue(all(c.answer is None and c.steps == [] for c in result.cases))
        with self.assertRaises(ValueError):
            _checked_case(answer("[1,2,3,4]", ("B1", "I know it.")), result.cases[1])

    async def test_no_fallback_for_invalid_student_output(self):
        choice = await self.preview(EQUAL, ["Add both", "divide by two"])
        for bad in (
            STUCK, "not JSON",
            answer("70.0000000000001", ("B1", "Add."), ("B2", "Divide.")),
            answer("65", ("B1", "Use weights."), ("B2", "Use a different divisor.")),
            answer("70", ("B1", "Add."), ("B99", "Divide.")),
            answer("70", ("B1", "Do everything.")),
            answer("70", ("B2", "Add."), ("B1", "Divide.")),
            answer("70", ("B1", " "), ("B2", "Divide.")),
            answer("70", ("B1", "calculation"), ("B2", "calculation")),
            '{"status":"ANSWER","answer":null,"steps":[]}',
            '{"status":"STUCK","answer":"70","steps":[]}',
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.provider.side_effect = [HALVE, bad]
                await exam_live(choice)

    async def test_grader_rejects_unsupported_reasoning_despite_right_ids(self):
        choice = await self.preview(EQUAL, ["Add both", "divide by two"])
        bad = answer("70", ("B1", "Multiply both."), ("B2", "Guess 70."))
        self.provider.side_effect = [HALVE, bad, '{"faithful":false,"feedback":"Invalid operation."}']
        with self.assertRaisesRegex(ValueError, "unsupported steps"):
            await exam_live(choice)
