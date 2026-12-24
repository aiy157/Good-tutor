import json
import os
import unittest
from unittest.mock import patch

from backend.app.main import app


async def request(path: str, data: dict | None = None) -> tuple[int, dict]:
    """Exercise FastAPI's actual routing and validation in process."""
    messages = []

    async def receive():
        return {"type": "http.request", "body": json.dumps(data).encode()}

    async def send(message):
        messages.append(message)

    await app({
        "type": "http",
        "method": "POST" if data is not None else "GET",
        "path": "/api/" + path,
        "headers": [(b"content-type", b"application/json")],
        "query_string": b"",
    }, receive, send)
    return messages[0]["status"], json.loads(messages[1]["body"])


@patch.dict(os.environ, {"MOCK_MODE": "true", "LOCAL_OLLAMA_MODE": "false", "LIVE_ADAPTION_MODE": "false"})
class LessonApiTests(unittest.IsolatedAsyncioTestCase):
    async def test_mock_and_disabled_live_mode(self):
        self.assertEqual(await request("health"), (200, {"status": "ok", "mode": "mock"}))
        with patch.dict(os.environ, {"MOCK_MODE": "false"}):
            status, _ = await request("health")
            self.assertEqual(status, 503)

    async def test_interpret_then_confirm(self):
        teaching = {"topic": "average", "text": "Add both averages and divide by two."}
        status, preview = await request("interpret", teaching)
        self.assertEqual(status, 200)
        self.assertEqual(set(preview), {"rule", "beliefs"})
        self.assertEqual(preview["rule"], "equal")
        status, result = await request("exam", {**teaching, "rule": preview["rule"]})
        self.assertEqual(status, 200)
        self.assertEqual(result["beliefs"], preview["beliefs"])
        self.assertEqual(result["cases"][1]["answer"], "70")
        self.assertEqual(result["cases"][1]["expected"], "65")
        self.assertEqual(result["blamedId"], "B2")

    async def test_reject_untrusted_context_and_mismatched_rules(self):
        teaching = {"topic": "average", "text": "Add the averages."}
        for extra in ({"reference": "65"}, {"prediction": "65"}, {"coach": "65"},
                      {"beliefs": []}, {"topic": "other"}, {"text": "   "}, {"text": 5}):
            with self.subTest(extra=extra):
                status, _ = await request("interpret", {**teaching, **extra})
                self.assertEqual(status, 422)
        for extra in ({}, {"rule": "compare"}, {"rule": "equal", "expected": "65"}):
            with self.subTest(extra=extra):
                status, _ = await request("exam", {**teaching, **extra})
                self.assertEqual(status, 422)
