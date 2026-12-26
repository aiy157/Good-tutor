"""Synthetic, offline Challenge Filo checks. No hosted SDK or credentials."""
import json
import os
import unittest
from decimal import Decimal, ROUND_HALF_UP
from unittest.mock import AsyncMock, patch

import httpx

from backend.app import live
from backend.app.main import app
from backend.app.schemas import Confirmation, Teaching
from backend.app.teaching import confirmed
from backend.app.verifier import evaluate


EQUAL = {"topic": "average", "text": "Add both class averages, then divide by two.", "rule": "equal"}
WEIGHTED = {
    "topic": "average", "rule": "weighted",
    "text": "Multiply each average by its class size. Add the products and divide by the total number of students.",
}


def solve(data, size):
    choice = Confirmation(**data, class_b_size=size)
    return evaluate(choice.topic, confirmed(choice), choice.class_b_size)


class ChallengeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.enterContext(patch.dict(os.environ, {"MOCK_MODE": "true"}, clear=True))
        self.client = await self.enterAsyncContext(httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://lesson.test",
        ))

    def test_both_rules_for_every_size(self):
        for size in range(1, 201):
            with self.subTest(size=size):
                naive = solve(EQUAL, size)
                weighted = solve(WEIGHTED, size)
                actual = Decimal(sum([80] * 10 + [60] * size)) / (10 + size)
                rounded = actual.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                expected = format(rounded.normalize(), "f")
                self.assertEqual(naive.cases[1].expected, expected)
                self.assertEqual(naive.cases[1].answer, "70")
                self.assertEqual(naive.cases[0].answer, "70")
                self.assertEqual(naive.blamedId, None if size == 10 else "B2")
                self.assertEqual(naive.nodes[1].status, "gray" if size == 10 else "red")
                self.assertIn(f"Class B has {size} student", naive.cases[1].prompt)
                self.assertEqual(naive.cases[1].prompt, weighted.cases[1].prompt)
                self.assertEqual(weighted.cases[1].answer, expected)
                self.assertEqual(weighted.cases[1].expected, expected)
                self.assertEqual(weighted.nodes[1].status, "gray" if size == 10 else "green")
                self.assertEqual(weighted.diagnosis, "verified")
                self.assertIsNone(weighted.blamedId)

    async def test_default_is_stable_and_challenge_is_scoped_to_one_exam(self):
        default = (await self.client.post("/api/exam", json=EQUAL)).json()
        for size, expected in ((1, "78.18"), (10, "70"), (54, "63.13"), (90, "62"),
                               (190, "61"), (200, "60.95"), (30, "65")):
            response = await self.client.post("/api/exam", json={**EQUAL, "class_b_size": size})
            self.assertEqual(response.status_code, 200)
            result = response.json()
            self.assertEqual(result["cases"][1]["expected"], expected)
            self.assertEqual(default["beliefs"], result["beliefs"])
            if size == 10:
                self.assertEqual(result["cases"][0], result["cases"][1])
                self.assertIn("Both rules agree", result["feedback"])
                self.assertIsNone(result["blamedId"])
            if size == 30:
                self.assertEqual(result, default)
        self.assertEqual((await self.client.post("/api/exam", json=EQUAL)).json(), default)

    async def test_only_an_integer_on_the_average_exam(self):
        for size in ("90", True, 1.0, None, 0, -1, 201, {}, []):
            r = await self.client.post("/api/exam", json={**EQUAL, "class_b_size": size})
            self.assertEqual(r.status_code, 422)
        for route, body in [
            ("interpret", {"topic": "average", "text": EQUAL["text"], "class_b_size": 90}),
            ("exam", {"topic": "merge", "text": "Concatenate.", "rule": "concat", "class_b_size": 30}),
            ("exam", {**EQUAL, "class_b_size": 90, "expected": "70"}),
            ("exam", {**EQUAL, "class_b_size": 90, "prediction": "Below 70"}),
        ]:
            r = await self.client.post("/api/" + route, json=body)
            self.assertEqual(r.status_code, 422)

    async def test_single_preview_can_test_new_size_without_leaking_checked_answer(self):
        with patch.object(live, "complete", new_callable=AsyncMock) as model:
            model.return_value = '{"rule":"equal","quotes":["Add both class averages","divide by two"]}'
            preview = await live.interpret_live(Teaching(topic="average", text=EQUAL["text"]))
            model.reset_mock()
            for size in (90, 10):
                lesson = solve(EQUAL, size)
                case = lesson.cases[1]
                reply = json.dumps({"status": "ANSWER", "answer": case.answer,
                                    "steps": [s.model_dump() for s in case.steps]})
                model.side_effect = [reply, reply, json.dumps({"faithful": True, "feedback": lesson.feedback})]
                result = await live.exam_live(Confirmation(**EQUAL, class_b_size=size, proof=preview.proof))
                self.assertEqual(result, lesson)
                self.assertEqual(model.await_count, 3)
                first, second, review = model.await_args_list
                for i, call in enumerate([first, second]):
                    self.assertEqual(call.kwargs["target"], "student")
                    data = json.loads(call.args[0].splitlines()[-1])
                    self.assertEqual(data, {
                        "question": result.cases[i].prompt,
                        "beliefs": [b.model_dump() for b in preview.student_input()],
                    })
                    self.assertNotIn("62", call.args[0])
                audit = json.loads(review.args[0].splitlines()[-1])
                self.assertEqual([c["inputs"]["size_b"] for c in audit["cases"]], [10, size])
                self.assertNotIn("62", review.args[0])
                model.reset_mock()

    async def test_decimal_replay_and_rejection_before_blame(self):
        lesson = solve(WEIGHTED, 54)
        preview_quotes = [b.quote for b in lesson.beliefs]
        with patch.object(live, "complete", new_callable=AsyncMock) as model:
            model.return_value = json.dumps({"rule": "weighted", "quotes": preview_quotes})
            preview = await live.interpret_live(Teaching(topic="average", text=WEIGHTED["text"]))
            confirmation = Confirmation(**WEIGHTED, class_b_size=54, proof=preview.proof)

            def answer(i, value):
                return json.dumps({"status": "ANSWER", "answer": value,
                                   "steps": [s.model_dump() for s in lesson.cases[i].steps]})

            model.side_effect = [answer(0, "70"), answer(1, "63.1300"),
                                 json.dumps({"faithful": True, "feedback": lesson.feedback})]
            result = await live.exam_live(confirmation)
            self.assertEqual(result.cases[1].answer, "63.13")
            for unsupported in ("63.129", "63.12", "63.13 points", "70"):
                model.reset_mock()
                model.side_effect = [answer(0, "70"), answer(1, unsupported)]
                with self.assertRaises(ValueError):
                    await live.exam_live(confirmation)
                self.assertEqual(model.await_count, 2)

    async def test_missing_rule_cannot_be_filled_by_the_challenge(self):
        with patch.object(live, "complete", new_callable=AsyncMock) as model:
            model.return_value = '{"rule":"unknown","quotes":[]}'
            teaching = Teaching(topic="average", text="Help me.")
            preview = await live.interpret_live(teaching)
            lesson = await live.exam_live(Confirmation(**teaching.model_dump(), rule="unknown",
                                                       proof=preview.proof, class_b_size=190))
            self.assertEqual(model.await_count, 1)
            self.assertEqual(lesson.cases[1].expected, "61")
            self.assertEqual(lesson.diagnosis, "stuck")
            self.assertIsNone(lesson.blamedId)
            self.assertIsNone(lesson.cases[1].answer)
