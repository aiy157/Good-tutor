"""Run the entire smoke workflow offline, intercepting only the external HTTP boundary."""
from collections import deque
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, patch

import httpx

from backend.app import pilot, provider


class PilotTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.enterContext(patch.dict(os.environ, {
            "LIVE_ADAPTION_MODE": "true", "ADAPTION_BASE_MODEL": "fixture",
            "ADAPTION_API_KEY": "private-test", "LIVE_MAX_CALLS": "5",
        }, clear=True))
        self.enterContext(patch.object(provider, "_calls", 0))
        self.enterContext(patch.object(provider, "_requests", deque()))
        self.stdout = self.enterContext(redirect_stdout(StringIO()))
        self.output = Path(self.enterContext(TemporaryDirectory()))
        self.post = AsyncMock(side_effect=self.dispatch)
        client = httpx.AsyncClient

        def offline(**kwargs):
            kwargs.setdefault("transport", httpx.MockTransport(self.post))
            return client(**kwargs)

        self.enterContext(patch.object(httpx, "AsyncClient", offline))
        student = {"status": "ANSWER", "answer": "70", "steps": [
            {"text": "80 + 60 = 140", "ids": ["B1"]}, {"text": "140 / 2 = 70", "ids": ["B2"]},
        ]}
        self.outputs = [
            {"rule": "equal", "quotes": ["Add both class averages", "divide by two"]},
            student, student, {"faithful": True, "feedback": "Check how the groups differ."},
            {"verdict": "CONTRADICTED", "learner_quote": "A triangle has four sides.",
             "source_quote": "A triangle has three sides."},
        ]

    def dispatch(self, req):
        self.assertEqual(str(req.url), provider.ADAPTION_CHAT_URL)
        self.assertEqual(req.method, "POST")
        data = self.outputs.pop(0)
        if isinstance(data, Exception):
            raise data
        return httpx.Response(200, json={
            "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": json.dumps(data)}}],
            "usage": {"prompt_tokens": 33, "completion_tokens": 21, "total_tokens": 54, "raw": "private-test"},
        })

    def report(self):
        path, = self.output.glob("*.json")
        raw = path.read_text()
        for sensitive in ("private-test", "triangle", "divide by two", "proof", "feedback", "B1"):
            self.assertNotIn(sensitive, raw + self.stdout.getvalue())
        self.assertIsNone(provider._pilot.get())
        return json.loads(raw)

    async def test_complete_smoke_requires_all_five_calls(self):
        await pilot.run_smoke(self.output)
        report = self.report()
        self.assertTrue(report["complete"])
        self.assertEqual(self.post.await_count, 5)
        self.assertEqual(report["routes"], {"interpret": 200, "exam": 200, "notes/review": 200})
        self.assertEqual(len(report["attempts"]), 5)
        for attempt in report["attempts"]:
            self.assertEqual(attempt["total_tokens"], 54)
            self.assertGreaterEqual(attempt["elapsed_ms"], 0)
            self.assertTrue(attempt["valid_envelope"])

    async def test_partial_failure_stops_before_grader_and_records_both_students(self):
        self.outputs[1] = httpx.ReadTimeout("private-test")
        with self.assertRaisesRegex(provider.ProviderError, "exam"):
            await pilot.run_smoke(self.output)
        report = self.report()
        self.assertFalse(report["complete"])
        self.assertEqual(self.post.await_count, 3)
        self.assertFalse(report["attempts"][1]["valid_envelope"])
        self.assertTrue(report["attempts"][2]["valid_envelope"])

    async def test_wrong_or_untraceable_result_stops_before_exam(self):
        self.outputs[0] = {"rule": "unknown", "quotes": []}
        with self.assertRaisesRegex(provider.ProviderError, "Extractor"):
            await pilot.run_smoke(self.output)
        self.assertFalse(self.report()["complete"])
        self.assertEqual(self.post.await_count, 1)

    async def test_guard_blocks_incompatible_configuration_before_spend(self):
        for env in [{"LIVE_MAX_CALLS": "4"}, {"LIVE_REQUESTS_PER_MINUTE": "2"},
                    {"LIVE_ADAPTION_MODE": "false"}, {"ADAPTION_FINETUNED_MODEL_ID": "student"}]:
            with self.subTest(env=env), patch.dict(os.environ, env), self.assertRaises(provider.ProviderError):
                await pilot.run_smoke(self.output)
        self.post.assert_not_called()
        self.assertFalse(list(self.output.iterdir()))

    async def test_cap_applies_even_outside_web_reservations(self):
        with provider.pilot_calls() as metrics:
            metrics.extend([{}] * 5)
            with self.assertRaises(provider.LimitError):
                await provider.complete("ignored", schema={"type": "object"})
        self.post.assert_not_called()
