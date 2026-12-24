"""Local lessons through FastAPI with all HTTP calls intercepted in process."""

from collections import deque
import json
import os
import unittest
from unittest.mock import patch

import httpx
from httpx import AsyncClient

from backend.app import provider
from backend.app.main import app


LOCAL = {"LOCAL_OLLAMA_MODE": "true", "MOCK_MODE": "false", "LIVE_ADAPTION_MODE": "false"}
HEADERS = {"X-Lesson-Mode": "local_ollama"}
TEACH = {"topic": "average", "text": "Teaching-marker. Add both averages and divide by two."}
EXTRACTED = {"rule": "equal", "quotes": ["Add both averages", "divide by two"]}
NOTES = {"text": "A triangle has four sides.", "passage": "Private-marker. A triangle has three sides."}
REVIEW = {"verdict": "CONTRADICTED", "learner_quote": NOTES["text"], "source_quote": "A triangle has three sides."}
STUDENT = {"status": "ANSWER", "steps": [
    {"text": "80 + 60 = 140", "ids": ["B1"]}, {"text": "140 / 2 = 70", "ids": ["B2"]},
], "answer": "70"}


def reply(content, **changes):
    return httpx.Response(200, json={
        "model": "qwen3:8b", "done": True, "done_reason": "stop",
        "message": {"role": "assistant", "content": json.dumps(content)}, **changes,
    })


class OllamaTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.enterContext(patch.dict(os.environ, LOCAL, clear=True))
        self.enterContext(patch.object(provider, "_calls", 0))
        self.enterContext(patch.object(provider, "_requests", deque()))
        self.browser = await self.enterAsyncContext(AsyncClient(
            base_url="http://lesson.test", transport=httpx.ASGITransport(app=app), trust_env=False,
        ))
        self.sent = []
        self.replies = deque()

        def dispatch(request):
            self.sent.append(request)
            self.assertTrue(self.replies, "Unexpected inference call")
            result = self.replies.popleft()
            if isinstance(result, Exception):
                raise result
            return result

        def client(**kwargs):
            self.assertFalse(kwargs["trust_env"])
            self.assertFalse(kwargs.get("follow_redirects", False))
            return AsyncClient(transport=httpx.MockTransport(dispatch), **kwargs)

        self.enterContext(patch.object(httpx, "AsyncClient", client))

    async def post(self, path, data, headers=HEADERS):
        return await self.browser.post("/api/" + path, json=data, headers=headers)

    async def test_local_health_and_default_endpoint_need_no_cloud_configuration(self):
        health = await self.browser.get("/api/health")
        self.assertEqual(health.json(), {"status": "ok", "mode": "local_ollama", "model": "qwen3:8b"})
        self.assertEqual(health.headers["cache-control"], "no-store")
        self.assertFalse(self.sent)
        self.replies.append(reply(EXTRACTED))
        result = await self.post("interpret", TEACH)
        self.assertEqual(result.status_code, 200)
        self.assertTrue(result.json()["proof"])
        self.assertEqual(str(self.sent[0].url), "http://127.0.0.1:11434/api/chat")
        # A CLI comparison outside the request must still require its own model.
        with self.assertRaises(provider.ProviderError):
            await provider.complete("CLI fixture", target="base")
        self.assertEqual(len(self.sent), 1)

    async def test_all_roles_use_isolated_local_calls_and_no_sponsor_quota(self):
        os.environ.update(
            LOCAL_OLLAMA_PORT="11437", OLLAMA_HOST="https://remote.invalid",
            ADAPTION_API_KEY="unused-secret", ADAPTION_BASE_MODEL="cloud-base",
            ADAPTION_FINETUNED_MODEL_ID="cloud-student",
            BASE_CHAT_URL="https://base.invalid/v1/chat/completions", BASE_CHAT_API_KEY="unused-secret",
            TUNED_CHAT_URL="https://tuned.invalid/v1/chat/completions", TUNED_CHAT_API_KEY="unused-secret",
            LIVE_MAX_CALLS="1", LIVE_REQUESTS_PER_MINUTE="1",
        )
        self.replies.extend([
            reply(REVIEW), reply(EXTRACTED), reply(STUDENT), reply(STUDENT),
            reply({"faithful": True, "feedback": "Consider the unequal class sizes."}),
        ])
        self.assertEqual((await self.post("notes/review", NOTES)).json(), REVIEW)
        preview = (await self.post("interpret", TEACH)).json()
        confirmation = {**TEACH, "rule": preview["rule"], "proof": preview["proof"]}
        result = (await self.post("exam", confirmation)).json()
        self.assertEqual(result["diagnosis"], "misconception")
        self.assertEqual(result["blamedId"], "B2")
        self.assertEqual(result["cases"][1]["expected"], "65")
        self.assertEqual(result["cases"][1]["answer"], "70")
        self.assertEqual(result["feedback"], "Consider the unequal class sizes.")
        self.assertEqual(provider._calls, 0)
        self.assertFalse(provider._requests)
        self.assertEqual(len(self.sent), 5)
        prompts = []
        for req in self.sent:
            self.assertEqual(req.method, "POST")
            self.assertEqual(str(req.url), "http://127.0.0.1:11437/api/chat")
            self.assertNotIn("authorization", req.headers)
            self.assertNotIn(b"unused-secret", req.content)
            body = json.loads(req.content)
            self.assertEqual(body["model"], "qwen3:8b")
            self.assertIs(body["stream"], False)
            self.assertIs(body["think"], False)
            self.assertEqual(body["options"]["temperature"], 0)
            self.assertNotIn("tools", body)
            message, = body["messages"]
            self.assertEqual(message["role"], "user")
            prompts.append(message["content"])
        self.assertIn("Private-marker", prompts[0])
        self.assertNotIn("Private-marker", "".join(prompts[1:]))
        self.assertIn("Teaching-marker", prompts[1])
        students = []
        for prompt in prompts[2:4]:
            self.assertNotIn("Teaching-marker", prompt)
            self.assertNotIn("65", prompt)
            data = json.loads(prompt.splitlines()[-1])
            self.assertEqual(set(data), {"question", "beliefs"})
            self.assertEqual(data["beliefs"], [
                {"id": b["id"], "statement": b["statement"]} for b in preview["beliefs"]
            ])
            students.append(data["question"])
        self.assertCountEqual(students, [case["prompt"] for case in result["cases"]])
        self.assertNotIn("65", prompts[4])
        self.assertNotIn('"passed"', prompts[4])
        formats = [json.loads(r.content)["format"] for r in self.sent]
        self.assertEqual(formats[0]["properties"]["verdict"]["enum"],
                         ["SUPPORTED", "CONTRADICTED", "INSUFFICIENT"])
        variants = formats[1]["anyOf"]
        self.assertEqual({s["properties"]["rule"]["const"]: s["properties"]["quotes"]["minItems"]
                          for s in variants}, {"equal": 2, "weighted": 2, "unknown": 0})
        self.assertEqual(formats[2], formats[3])
        self.assertNotIn("65", json.dumps(formats[2]))
        self.assertNotIn("expected", json.dumps(formats[2]))
        self.assertIn(result["feedback"], formats[4]["properties"]["feedback"]["enum"])

    async def test_reject_invalid_flags_and_ports_before_inference(self):
        for changes in (
            {"HOST": "0.0.0.0"}, {"HOST": "remote.invalid"},
            {"MOCK_MODE": "true"}, {"LIVE_ADAPTION_MODE": "true", "ADAPTION_API_KEY": "test",
                                    "ADAPTION_BASE_MODEL": "base"},
            {"LOCAL_OLLAMA_MODE": "maybe"}, {"LOCAL_OLLAMA_MODE": "false"},
            *({"LOCAL_OLLAMA_PORT": port} for port in ("0", "-1", "65536", "abc", "80@remote.invalid")),
        ):
            with self.subTest(changes=changes), patch.dict(os.environ, changes):
                self.assertEqual((await self.browser.get("/api/health")).status_code, 503)
        self.assertFalse(self.sent)

    async def test_old_tabs_cannot_switch_provider_implicitly(self):
        for headers in ({}, {"X-Lesson-Mode": "mock"}, {"X-Lesson-Mode": "live_adaption"}):
            self.assertEqual((await self.post("notes/review", NOTES, headers)).status_code, 409)
        with patch.dict(os.environ, {"MOCK_MODE": "true"}, clear=True):
            self.assertEqual((await self.post("interpret", TEACH)).status_code, 409)
        with patch.dict(os.environ, {"LIVE_ADAPTION_MODE": "true", "MOCK_MODE": "false",
                                    "ADAPTION_API_KEY": "test", "ADAPTION_BASE_MODEL": "base"}, clear=True):
            self.assertEqual((await self.post("notes/review", NOTES)).status_code, 409)
        self.assertFalse(self.sent)

    async def test_edited_teaching_cannot_reuse_preview(self):
        self.replies.append(reply(EXTRACTED))
        proof = (await self.post("interpret", TEACH)).json()["proof"]
        changed = {**TEACH, "text": TEACH["text"] + " Edited.", "rule": "equal", "proof": proof}
        self.assertEqual((await self.post("exam", changed)).status_code, 409)
        self.assertEqual(len(self.sent), 1)

    async def test_local_input_limit_counts_characters_and_does_not_truncate(self):
        over = "ก" * 2001
        for route, data in (
            ("interpret", {**TEACH, "text": over}),
            ("exam", {**TEACH, "rule": "equal", "text": over}),
            ("notes/review", {**NOTES, "text": over}),
            ("notes/review", {**NOTES, "passage": over}),
        ):
            with self.subTest(route=route):
                result = await self.post(route, data)
                self.assertEqual(result.status_code, 422)
                self.assertNotIn(over, result.text)
        self.assertFalse(self.sent)
        self.replies.append(reply({"verdict": "INSUFFICIENT", "learner_quote": "", "source_quote": ""}))
        result = await self.post("notes/review", {**NOTES, "passage": over[:2000]})
        self.assertEqual(result.status_code, 200)
        self.assertIn(over[:2000], json.loads(self.sent[0].content)["messages"][0]["content"])

    async def test_bad_transport_does_not_leak_notes_or_fall_back(self):
        for failure in (
            httpx.ConnectError("Private-marker"), httpx.ReadTimeout("Private-marker"),
            httpx.Response(307, headers={"location": "https://remote.invalid"}),
            httpx.Response(404, json={"error": "Private-marker"}),
            httpx.Response(200, text="Private-marker"),
            reply(REVIEW, model="different"), reply(REVIEW, done=False),
            reply(REVIEW, done_reason="length"),
            reply(REVIEW, message={"role": "user", "content": json.dumps(REVIEW)}),
            reply(REVIEW, message={"role": "assistant", "content": " "}),
            reply(REVIEW, message={"role": "assistant", "content": json.dumps(REVIEW),
                                   "tool_calls": [{"function": {"name": "unexpected"}}]}),
        ):
            with self.subTest(failure=failure):
                self.replies.append(failure)
                count = len(self.sent)
                result = await self.post("notes/review", NOTES)
                self.assertEqual(result.status_code, 503)
                self.assertNotIn("Private-marker", result.text)
                self.assertEqual(len(self.sent), count + 1)

    async def test_invalid_model_output_is_not_a_grade(self):
        self.replies.extend([reply({"wrong": "Teaching-marker"}), reply({**REVIEW, "source_quote": "invented"})])
        result = await self.post("interpret", TEACH)
        self.assertEqual(result.status_code, 502)
        self.assertNotIn("Teaching-marker", result.text)
        notes = await self.post("notes/review", NOTES)
        self.assertEqual(notes.json(), {"verdict": "INSUFFICIENT", "learner_quote": "", "source_quote": ""})
