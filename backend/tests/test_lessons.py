import unittest

from pydantic import ValidationError

from backend.app.schemas import ActiveBelief, Attempt, Confirmation, ExamResult, Teaching
from backend.app.student import Classes, Lists, play
from backend.app.teaching import confirmed, interpret
from backend.app.verifier import evaluate


EQUAL = "Add both class averages, then divide by two."
WEIGHTED = "Multiply each average by its class size. Add the totals and divide by the number of students."
CONCAT = "Concatenate left then right."
COMPARE = "Compare the first elements, take the smaller and append the rest."


def run_lesson(topic, text):
    return evaluate(topic, interpret(Teaching(topic=topic, text=text)))


class LessonTests(unittest.TestCase):
    def test_average_trace(self):
        for text in (
            EQUAL, "บวกค่าเฉลี่ยของทั้งสองห้องแล้วหารด้วยสอง", "(a + b) / 2",
            "Take the average of both classrooms, add them together, then divide by two.",
            "เอาคะแนนเฉลี่ยของทั้งสองห้องมาบวกกัน แล้วหารสอง",
        ):
            with self.subTest(text=text):
                result = run_lesson("average", text)
                self.assertEqual(result.rule, "equal")
                self.assertEqual(result.diagnosis, "misconception")
                self.assertEqual([c.answer for c in result.cases], ["70", "70"])
                self.assertEqual([c.expected for c in result.cases], ["70", "65"])
                self.assertEqual([n.status for n in result.nodes], ["green", "red", "yellow"])
                self.assertEqual(result.blamedId, "B2")
                self.assertEqual(result.cases[-1].steps[-1].ids, ["B2"])
                self.assertTrue(all(b.quote and b.quote in text for b in result.beliefs))

    def test_exact_quote(self):
        result = run_lesson("average", "  Add both class averages, then DIVIDE   by two! ")
        self.assertEqual(result.beliefs[1].quote, "DIVIDE   by two")

    def test_weighted_replay(self):
        for text in (WEIGHTED, "คูณค่าเฉลี่ยด้วยจำนวนคน แล้วรวมและหารด้วยจำนวนนักเรียนทั้งหมด"):
            with self.subTest(text=text):
                result = run_lesson("average", text)
                self.assertEqual(result.rule, "weighted")
                self.assertEqual([c.answer for c in result.cases], ["70", "65"])
                self.assertEqual(result.diagnosis, "verified")
                self.assertIsNone(result.blamedId)
                self.assertTrue(all(n.status == "green" for n in result.nodes))
                self.assertTrue(all(b.quote and b.quote in text for b in result.beliefs))

    def test_merge_changes_just_one_condition(self):
        for text in (CONCAT, "นำสองฝั่งที่เรียงแล้วมาต่อกันโดยวางฝั่งซ้ายก่อน",
                     "Join the entire left list to the front of the right list."):
            with self.subTest(text=text):
                result = run_lesson("merge", text)
                self.assertEqual(result.rule, "concat")
                self.assertEqual(result.diagnosis, "misconception")
                self.assertEqual(result.blamedId, "B1")
                self.assertEqual(result.cases[1].answer, "[1, 4, 2, 3]")
                self.assertEqual(result.cases[1].expected, "[1, 2, 3, 4]")
                self.assertTrue(result.cases[0].passed)

    def test_compare_replay(self):
        for text in (COMPARE, "เทียบตัวหน้า หยิบตัวที่น้อยกว่า แล้วต่อส่วนที่เหลือ"):
            with self.subTest(text=text):
                result = run_lesson("merge", text)
                self.assertEqual(result.rule, "compare")
                self.assertTrue(all(c.passed for c in result.cases))
                self.assertEqual(result.cases[1].steps[-1].ids, ["B2"])
                self.assertEqual(result.diagnosis, "verified")
                self.assertIsNone(result.blamedId)

    def test_omit_incomplete_or_conflicting_teaching(self):
        for topic, text in (
            ("average", "The answer is 65."),
            ("average", "Add both class averages."),
            ("average", "Multiply each average by its class size."),
            ("average", "Do not add both class averages and divide by two."),
            ("average", "When classes have equal sizes, add the averages and divide by 2."),
            ("average", EQUAL + " " + WEIGHTED),
            ("merge", "Compare the first elements, take the smaller."),
            ("merge", "ต่อฝั่งขวาก่อน"),
            ("merge", "Concatenate right then left."),
            ("merge", CONCAT + " " + COMPARE),
        ):
            with self.subTest(text=text):
                result = run_lesson(topic, text)
                self.assertEqual(result.rule, "unknown")
                self.assertEqual(result.diagnosis, "stuck")
                self.assertEqual(result.nodes[1].status, "orange")
                self.assertIsNone(result.blamedId)
                self.assertTrue(all(c.answer is None and not c.steps for c in result.cases))

    def test_confirmation_overrides_auto_match_without_inventing_source(self):
        choice = Confirmation(topic="average", text=EQUAL, rule="weighted")
        teaching = confirmed(choice)
        self.assertTrue(all(b.quote == "" for b in teaching.beliefs))
        self.assertEqual(evaluate("average", teaching).diagnosis, "verified")
        withdrawn = confirmed(Confirmation(topic="average", text=WEIGHTED, rule="unknown"))
        self.assertEqual(evaluate("average", withdrawn).diagnosis, "stuck")

    def test_student_receives_only_active_rules_and_public_facts(self):
        teaching = interpret(Teaching(topic="average", text=WEIGHTED))
        student_input = teaching.student_input()
        self.assertTrue(all(set(b.model_dump()) == {"id", "statement"} for b in student_input))
        # Fresh numbers guard against hard-coded scores and guessed answers.
        case = Classes(1, 30, 3, 10)
        self.assertIsNone(play(case, ()).answer)
        self.assertIsNone(play(case, student_input[:1]).answer)
        self.assertIsNone(play(case, (ActiveBelief(id="B2", statement="15"),)).answer)
        self.assertEqual(play(case, student_input).answer, "15")
        equal = interpret(Teaching(topic="average", text=EQUAL))
        self.assertEqual(play(case, equal.student_input()).answer, "20")

    def test_merge_preserves_duplicates_and_tail(self):
        rules = interpret(Teaching(topic="merge", text=COMPARE)).student_input()
        self.assertEqual(play(Lists((2, 4), (2, 3, 5)), rules).answer, "[2, 2, 3, 4, 5]")
        self.assertEqual(play(Lists((), (3, 4)), rules).answer, "[3, 4]")

    def test_enforce_citation_lock(self):
        with self.assertRaises(ValidationError):
            Attempt(answer="65", steps=[])
        result = run_lesson("average", EQUAL).model_dump()
        result["cases"][1]["steps"][0]["ids"] = ["B99"]
        with self.assertRaises(ValidationError):
            ExamResult.model_validate(result)
        result = run_lesson("average", WEIGHTED).model_dump()
        result["blamedId"] = "B2"
        with self.assertRaises(ValidationError):
            ExamResult.model_validate(result)
