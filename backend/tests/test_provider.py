"""Offline HTTP integration tests. Both the browser and provider use in-process transports."""

from collections import deque
import json
import os
import unittest
from unittest.mock import patch

import httpx
from httpx import AsyncClient

from backend.app import provider
from backend.app.main import app


LIVE = {
    "MOCK_MODE": "false",
    "LIVE_ADAPTION_MODE": "true",
    "ADAPTION_API_KEY": "test-adaption-only",
    "ADAPTION_BASE_MODEL": "base-fixture",
}
TUNED = {
    "ADAPTION_FINETUNED_MODEL_ID": "student-fixture",
    "TUNED_CHAT_URL": "https://tuned.invalid/v1/chat/completions",
    "TUNED_CHAT_API_KEY": "test-student-only",
}
HEADERS = {"X-Lesson-Mode": "live_adaption"}
TEACH = {"topic": "average", "text": "Add both averages and divide by two."}
NOTES = {"text": "The sign is blue.", "passage": "Lecture 4. The sign is blue. Private-marker."}
SUPPORTED = {"verdict": "SUPPORTED", "learner_quote": NOTES["text"], "source_quote": NOTES["text"]}
ABSTAIN = {"verdict": "INSUFFICIENT", "learner_quote": "", "source_quote": ""}


def response(*chunks):
    return httpx.Response(200, json={
        "status": "completed",
        "output": [
            {"type": "reasoning", "summary": "excluded"},
            {"type": "message", "role": "assistant", "status": "completed",
             "content": [{"type": "output_text", "text": text} for text in chunks]},
        ],
    })


def chat(content):
    return httpx.Response(200, json={"choices": [{
        "finish_reason": "stop", "message": {"role": "assistant", "content": content},
    }]})


def hosted(*ids):
    return httpx.Response(200, json={
        "object": "list", "data": [{"object": "model", "id": model} for model in ids],
    })


class ProviderTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.enterContext(patch.dict(os.environ, LIVE, clear=True))
        self.enterContext(patch.object(provider, "_calls", 0))
        self.enterContext(patch.object(provider, "_requests", deque()))
        self.browser = await self.enterAsyncContext(AsyncClient(
            base_url="http://lesson.test", transport=httpx.ASGITransport(app=app), trust_env=False,
        ))
        self.sent = []
        self.replies = deque()

        def dispatch(request):
            self.sent.append(request)
            self.assertTrue(self.replies, "Unexpected model call")
            reply = self.replies.popleft()
            if isinstance(reply, Exception):
                raise reply
            return reply

        def client(**options):
            self.assertFalse(options["trust_env"])
            self.assertFalse(options["follow_redirects"])
            return AsyncClient(transport=httpx.MockTransport(dispatch), **options)

        self.enterContext(patch.object(provider.httpx, "AsyncClient", client))

    async def post(self, route, body, headers=HEADERS):
        return await self.browser.post("/api/" + route, json=body, headers=headers)

    async def test_hosted_access_lists_direct_models_without_inference(self):
        base = LIVE["ADAPTION_BASE_MODEL"]
        student = TUNED["ADAPTION_FINETUNED_MODEL_ID"]
        for settings, models in (
            ({}, [base]),
            ({"ADAPTION_FINETUNED_MODEL_ID": student}, [student, "other", base]),
            (TUNED, [base]),  # A separately hosted Student is outside Adaption's catalog.
        ):
            with self.subTest(settings=settings), patch.dict(os.environ, settings):
                self.replies.append(hosted(*models))
                self.assertIsNone(await provider.check_hosted_access())
                req = self.sent[-1]
                self.assertEqual(req.method, "GET")
                self.assertEqual(str(req.url), "https://api.prod.adaptionlabs.ai/api/v1/models?type=hosted")
                self.assertEqual(req.headers["authorization"], "Bearer " + LIVE["ADAPTION_API_KEY"])
                self.assertFalse(req.content)
        self.assertEqual(len(self.sent), 3)
        self.assertEqual(provider._calls, 0)
        self.assertFalse(provider._requests)

    async def test_hosted_access_rejects_missing_models_bad_lists_and_http_failures(self):
        base = LIVE["ADAPTION_BASE_MODEL"]
        student = TUNED["ADAPTION_FINETUNED_MODEL_ID"]
        os.environ["ADAPTION_FINETUNED_MODEL_ID"] = student
        models = hosted(base, student).json()["data"]
        for reply in (
            hosted(), hosted(base), hosted(student), hosted(base, student + "-other"),
            httpx.Response(200, json={"object": "other", "data": models}),
            httpx.Response(200, json={"object": "list", "data": {}}),
            httpx.Response(200, json={"object": "list", "data": [models[0], {"id": student}]}),
            httpx.Response(200, text="Private-marker"),
            httpx.Response(401, text="Private-marker"),
            httpx.Response(307, headers={"Location": "https://redirect.invalid"}),
            httpx.ReadTimeout("Private-marker"),
        ):
            with self.subTest(reply=reply):
                self.replies.append(reply)
                with self.assertRaises(provider.ProviderError) as error:
                    await provider.check_hosted_access()
                self.assertNotIn("Private-marker", str(error.exception))
                self.assertFalse(self.replies)
                self.assertEqual(self.sent[-1].method, "GET")
        self.assertEqual(provider._calls, 0)

    async def test_responses_payload_and_nested_text(self):
        self.replies.append(response("one", " two"))
        self.assertEqual(await provider.complete("คำสอน", target="student"), "one two")
        req, = self.sent
        self.assertEqual(req.method, "POST")
        self.assertEqual(str(req.url), "https://api.prod.adaptionlabs.ai/api/v1/responses")
        self.assertEqual(req.headers["authorization"], "Bearer " + LIVE["ADAPTION_API_KEY"])
        self.assertEqual(json.loads(req.content), {
            "input": "คำสอน", "model": LIVE["ADAPTION_BASE_MODEL"], "temperature": 0,
            "store": False, "agentic_memory": False, "self_improvement": False,
            "max_output_tokens": provider.MAX_OUTPUT,
        })
        os.environ["ADAPTION_FINETUNED_MODEL_ID"] = "direct-student"
        self.replies.append(httpx.Response(200, json={"status": "completed", "output_text": "ok"}))
        self.assertEqual(await provider.complete("next", target="student"), "ok")
        self.assertEqual(json.loads(self.sent[-1].content)["model"], "direct-student")

    async def test_capture_only_explicit_usage_counters_and_keep_missing_cost_unknown(self):
        with patch.dict(os.environ, TUNED):
            self.replies.append(hosted(LIVE["ADAPTION_BASE_MODEL"]))
            await provider.check_hosted_access(base_only=True)
        for usage, expected in (
            ({"input_tokens": 7, "output_tokens": 2, "total_tokens": 9, "cost": 0.003, "raw": "private"},
             {"input_tokens": 7, "output_tokens": 2, "total_tokens": 9, "cost_usd": 0.003}),
            ({"cost": None, "total_tokens": -10, "input_tokens": True}, {}),
            ({"total_tokens": 4}, {"total_tokens": 4}),
        ):
            self.replies.append(httpx.Response(200, json={**response("done").json(), "usage": usage}))
            with provider.capture_usage() as record:
                self.assertEqual(await provider.complete("synthetic"), "done")
            self.assertEqual(record, expected)
            self.assertIsNone(provider._usage.get())

    async def test_structured_benchmark_counters_exclude_unverified_billing(self):
        response_data = {**chat("ok").json(), "usage": {
            "prompt_tokens": 10, "completion_tokens": 7, "total_tokens": 17, "cost": 10, "raw": "private",
        }}
        self.replies.append(httpx.Response(200, json=response_data))
        with provider.capture_usage() as record:
            self.assertEqual(await provider.complete("synthetic", schema={"type": "object"}), "ok")
        self.assertEqual(record, {"input_tokens": 10, "output_tokens": 7, "total_tokens": 17})

    async def test_reject_partial_responses_tools_and_refusals(self):
        good = response("ok").json()
        msg = good["output"][1]
        choice = chat("ok").json()["choices"][0]
        for update in ({"status": "incomplete"}, {"error": {"message": "private"}},
                       {"output": [{"type": "function_call"}]}, {"output_text": " ", "output": []},
                       {"output": [{**msg, "role": "user"}]},
                       {"output": [{**msg, "status": "incomplete"}]},
                       {"output": [{**msg, "content": [{"type": "refusal"}]}]}):
            with self.subTest(update=update), self.assertRaises(provider.ProviderError):
                provider._reply({**good, **update}, False)
        for choices in ([], [choice, choice], [{**choice, "finish_reason": "length"}],
                        [{**choice, "message": {**choice["message"], "tool_calls": [{}]}}],
                        [{**choice, "message": {**choice["message"], "refusal": "No"}}]):
            with self.subTest(choices=choices), self.assertRaises(provider.ProviderError):
                provider._reply({"choices": choices}, True)

    async def test_separate_chat_credentials_and_anonymous_loopback(self):
        os.environ.update(TUNED, BASE_CHAT_URL="https://base.invalid/v1/chat/completions",
                          BASE_CHAT_API_KEY="test-base-only")
        self.replies.extend([chat("a"), chat("b"), chat("c")])
        self.assertEqual(await provider.complete("first"), "a")
        self.assertEqual(await provider.complete("second", target="student"), "b")
        os.environ.update(TUNED_CHAT_URL="http://127.0.0.1:8001/v1/chat/completions",
                          TUNED_CHAT_API_KEY="")
        self.assertEqual(await provider.complete("third", target="tuned"), "c")
        base, tuned, local = self.sent
        self.assertEqual(base.headers["authorization"], "Bearer test-base-only")
        self.assertEqual(tuned.headers["authorization"], "Bearer test-student-only")
        self.assertNotIn("authorization", local.headers)
        self.assertEqual(json.loads(tuned.content), {
            "messages": [{"role": "user", "content": "second"}],
            "model": "student-fixture", "temperature": 0, "max_tokens": provider.MAX_OUTPUT,
        })

    async def test_invalid_config_never_reaches_provider(self):
        for cfg in (
            {"MOCK_MODE": "true"}, {"LIVE_ADAPTION_MODE": "false"}, {"MOCK_MODE": "maybe"},
            {"LIVE_MAX_CALLS": "0"}, {"LIVE_REQUESTS_PER_MINUTE": "NaN"},
            {"ADAPTION_BASE_MODEL": "stack:has-memory"}, {"ADAPTION_API_KEY": ""},
            {"BASE_CHAT_URL": TUNED["TUNED_CHAT_URL"]}, {"TUNED_CHAT_URL": TUNED["TUNED_CHAT_URL"]},
            {**TUNED, "TUNED_CHAT_API_KEY": ""},
            *({**TUNED, "TUNED_CHAT_URL": url} for url in [
                "http://remote.invalid/v1/chat/completions",
                "https://secret@remote.invalid/v1/chat/completions",
                "https://remote.invalid/v1/chat/completions?secret=private",
                "https://remote.invalid:bad/v1/chat/completions",
                "https://remote.invalid:0/v1/chat/completions",
                "https://remote.invalid/v1/responses",
            ]),
        ):
            with self.subTest(cfg=cfg), patch.dict(os.environ, cfg):
                result = await self.browser.get("/api/health")
                self.assertEqual(result.status_code, 503)
                self.assertEqual(result.json(), {"detail": "Lesson service configuration unavailable."})
        self.assertFalse(self.sent)

    async def test_stale_ui_validation_and_proof_block_outbound_requests(self):
        health = await self.browser.get("/api/health")
        self.assertEqual(health.json(), {"status": "ok", "mode": "live_adaption"})
        self.assertEqual(health.headers["cache-control"], "no-store")
        for headers in ({}, {"X-Lesson-Mode": "mock"}):
            self.assertEqual((await self.post("interpret", TEACH, headers)).status_code, 409)
        invalid = await self.post("interpret", {**TEACH, "extra": NOTES["passage"]})
        self.assertEqual(invalid.status_code, 422)
        self.assertNotIn("Private-marker", invalid.text)
        self.assertEqual((await self.post("exam", {**TEACH, "rule": "equal"})).status_code, 409)
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual((await self.post("interpret", TEACH)).status_code, 409)
            self.assertEqual((await self.post("notes/review", NOTES, {})).status_code, 503)
        self.assertFalse(self.sent)

    def hosted_chat_payload(self, request, model, fields):
        self.assertEqual(request.method, "POST")
        self.assertEqual(str(request.url), "https://api.prod.adaptionlabs.ai/api/v1/chat/completions")
        self.assertEqual(request.headers["authorization"], "Bearer " + LIVE["ADAPTION_API_KEY"])
        body = json.loads(request.content)
        message, = body["messages"]
        prompt = message["content"]
        spec = body["response_format"]["json_schema"]
        self.assertRegex(spec["name"], r"^[a-zA-Z0-9_-]{1,64}$")
        self.assertIs(spec["strict"], True)
        schema = spec["schema"]
        self.assertEqual(body, {
            "model": model, "temperature": 0, "max_completion_tokens": provider.MAX_OUTPUT,
            "store": False,
            "messages": [{"role": "user", "content": prompt}],
            "response_format": {"type": "json_schema", "json_schema": {
                "name": spec["name"], "strict": True, "schema": schema,
            }},
        })
        self.assertEqual(schema["type"], "object")
        self.assertEqual(set(schema["properties"]), fields)
        self.assertEqual(set(schema["required"]), fields)
        self.assertIs(schema["additionalProperties"], False)
        return json.loads(prompt.splitlines()[-1]), schema["properties"]

    async def run_live_lesson(self):
        extracted = {"rule": "equal", "quotes": ["Add both averages", "divide by two"]}
        student = json.dumps({"status": "ANSWER", "answer": "70", "steps": [
            {"text": "80 + 60", "ids": ["B1"]}, {"text": "140 / 2", "ids": ["B2"]},
        ]})
        teaching = {**TEACH, "text": "Teaching-marker. " + TEACH["text"]}
        self.replies.extend([chat(json.dumps(extracted)), chat(student), chat(student),
                             chat(json.dumps({"faithful": True, "feedback": "Check how the groups differ."}))])
        preview = await self.post("interpret", teaching)
        self.assertEqual(preview.status_code, 200)
        result = await self.post("exam", {**teaching, "rule": "equal", "proof": preview.json()["proof"]})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["diagnosis"], "misconception")
        return preview.json(), result.json()

    async def test_direct_chat_isolates_all_four_web_roles(self):
        base = LIVE["ADAPTION_BASE_MODEL"]
        student = TUNED["ADAPTION_FINETUNED_MODEL_ID"]
        os.environ["ADAPTION_FINETUNED_MODEL_ID"] = student
        self.replies.append(chat(json.dumps(SUPPORTED)))
        self.assertEqual((await self.post("notes/review", NOTES)).json(), SUPPORTED)
        preview, result = await self.run_live_lesson()
        notes, extraction, first, second, grader = self.sent
        self.assertEqual(provider._calls, 5)
        passage, fields = self.hosted_chat_payload(notes, base, set(SUPPORTED))
        self.assertEqual(passage, NOTES)
        self.assertCountEqual(fields["verdict"]["enum"], ["SUPPORTED", "CONTRADICTED", "INSUFFICIENT"])
        source, fields = self.hosted_chat_payload(extraction, base, {"rule", "quotes"})
        self.assertCountEqual(fields["rule"]["enum"], ["equal", "weighted", "unknown"])
        self.assertIn("Teaching-marker", source["text"])
        questions = []
        for req in (first, second):
            payload, fields = self.hosted_chat_payload(req, student, {"status", "answer", "steps"})
            self.assertCountEqual(fields["status"]["enum"], ["ANSWER", "STUCK"])
            self.assertEqual(set(fields["steps"]["items"]["properties"]), {"ids", "text"})
            self.assertEqual(set(payload), {"question", "beliefs"})
            self.assertEqual(payload["beliefs"], [
                {"id": b["id"], "statement": b["statement"]} for b in preview["beliefs"]
            ])
            questions.append(payload["question"])
        self.assertCountEqual(questions, [case["prompt"] for case in result["cases"]])
        review, fields = self.hosted_chat_payload(grader, base, {"faithful", "feedback"})
        self.assertEqual(fields["feedback"]["enum"], review["feedback_options"])
        self.assertIn(result["feedback"], review["feedback_options"])
        self.assertEqual(result["cases"][1]["expected"], "65")
        for req in (extraction, first, second, grader):
            self.assertNotIn(b"Private-marker", req.content)
            self.assertNotIn(b"expected", req.content)
            self.assertNotIn(b"65", req.content)
        for req in (first, second, grader):
            self.assertNotIn(b"Teaching-marker", req.content)

    async def test_external_student_keeps_its_own_credentials_and_chat_contract(self):
        os.environ.update(TUNED)
        await self.run_live_lesson()
        self.assertEqual([r.url.host for r in self.sent], [
            "api.prod.adaptionlabs.ai", "tuned.invalid", "tuned.invalid", "api.prod.adaptionlabs.ai",
        ])
        self.assertEqual(provider._calls, 4)
        for req in self.sent[1:3]:
            self.assertEqual(req.headers["authorization"], "Bearer test-student-only")
            body = json.loads(req.content)
            self.assertEqual(set(body), {"messages", "model", "temperature", "max_tokens"})
            self.assertEqual(body["model"], TUNED["ADAPTION_FINETUNED_MODEL_ID"])
            payload = body["messages"][0]["content"].splitlines()[-1]
            self.assertEqual(set(json.loads(payload)), {"question", "beliefs"})

    async def test_request_window_shared_by_routes_and_resets_after_one_minute(self):
        os.environ["LIVE_REQUESTS_PER_MINUTE"] = "1"
        self.replies.extend([chat(json.dumps(SUPPORTED)), chat(json.dumps(SUPPORTED))])
        with patch.object(provider, "monotonic", side_effect=[10, 69, 70]):
            self.assertEqual((await self.post("notes/review", NOTES)).status_code, 200)
            self.assertEqual((await self.post("interpret", TEACH)).status_code, 429)
            self.assertEqual((await self.post("notes/review", NOTES)).status_code, 200)
        self.assertEqual(len(self.sent), 2)
        self.assertFalse(provider._web.get())

    async def test_failed_calls_spend_budget_and_no_retries(self):
        os.environ["LIVE_MAX_CALLS"] = "1"
        self.replies.append(httpx.ReadTimeout("Private-marker"))
        failure = await self.post("interpret", TEACH)
        self.assertEqual(failure.status_code, 503)
        self.assertNotIn("Private-marker", failure.text)
        self.assertEqual((await self.post("notes/review", NOTES)).status_code, 429)
        self.assertEqual(len(self.sent), 1)
        self.assertEqual((await self.browser.get("/api/health")).status_code, 200)

    async def test_low_budget_rejects_whole_exam_before_charging(self):
        os.environ["LIVE_MAX_CALLS"] = "2"
        self.replies.extend([
            chat('{"rule":"unknown","quotes":[]}'),
            chat('{"status":"STUCK","answer":null,"steps":[]}'),
        ])
        teaching = {"topic": "average", "text": "I forgot how."}
        preview = await self.post("interpret", teaching)
        exam = await self.post("exam", {
            **teaching, "rule": "equal", "proof": preview.json()["proof"],
        })
        self.assertEqual(exam.status_code, 429)
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(provider._calls, 1)

    async def test_empty_rules_stop_without_a_paid_exam(self):
        os.environ["LIVE_MAX_CALLS"] = "1"
        self.replies.append(chat('{"rule":"unknown","quotes":[]}'))
        teaching = {"topic": "average", "text": "I forgot how."}
        preview = await self.post("interpret", teaching)
        result = await self.post("exam", {
            **teaching, "rule": "unknown", "proof": preview.json()["proof"],
        })
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["diagnosis"], "stuck")
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(provider._calls, 1)

    async def test_skipped_grader_returns_its_reservation(self):
        os.environ["LIVE_MAX_CALLS"] = "4"
        self.replies.extend([chat('{"rule":"unknown","quotes":[]}'),
                             chat("bad"), chat("bad"), chat(json.dumps(ABSTAIN))])
        preview = await self.post("interpret", TEACH)
        rejected = await self.post("exam", {
            **TEACH, "rule": "weighted", "proof": preview.json()["proof"],
        })
        self.assertEqual(rejected.status_code, 502)
        self.assertEqual(provider._calls, 3)
        self.assertEqual((await self.post("notes/review", NOTES)).status_code, 200)
        self.assertEqual(provider._calls, 4)

    async def test_sanitized_errors_and_redirect_rejection(self):
        for reply in (httpx.Response(401, text="Private-marker"),
                      httpx.Response(307, headers={"Location": "https://redirect.invalid"}),
                      httpx.Response(200, text="Private-marker"), httpx.ConnectError("Private-marker"),
                      httpx.InvalidURL("Private-marker")):
            self.replies.append(reply)
            result = await self.post("notes/review", NOTES)
            self.assertEqual(result.status_code, 503)
            self.assertEqual(result.json(), {"detail": "Live model unavailable."})
        self.assertEqual(len(self.sent), 5)

    async def test_notes_review_never_sends_the_lecture_to_the_tuned_student(self):
        os.environ.update(TUNED)
        conflict = {**NOTES, "text": "The sign is red."}
        contradicted = {**SUPPORTED, "verdict": "CONTRADICTED", "learner_quote": conflict["text"]}
        for data, verdict in ((NOTES, SUPPORTED), (conflict, contradicted)):
            self.replies.append(chat(json.dumps(verdict)))
            result = await self.post("notes/review", data)
            self.assertEqual(result.json(), verdict)
            req = self.sent[-1]
            passage, _ = self.hosted_chat_payload(req, LIVE["ADAPTION_BASE_MODEL"], set(verdict))
            self.assertEqual(passage, data)

    async def test_notes_abstain_on_unmatched_or_missing_evidence(self):
        for change in ({"source_quote": "hallucination"}, {"learner_quote": "private"},
                       {"verdict": "INSUFFICIENT"}, {"source_quote": " "}, {"learner_quote": ""}):
            self.replies.append(chat(json.dumps({**SUPPORTED, **change})))
            result = await self.post("notes/review", NOTES)
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.json(), ABSTAIN)

    async def test_notes_invalid_verdict_and_invalid_student_text_do_not_echo_errors(self):
        for output in ("Private-marker", json.dumps({**SUPPORTED, "verdict": "PASS"}),
                       json.dumps({**SUPPORTED, "explanation": "Private-marker"})):
            self.replies.append(chat(output))
            result = await self.post("notes/review", NOTES)
            self.assertEqual(result.status_code, 502)
            self.assertEqual(result.json(), {"detail": "Model response could not be verified."})
        invalid = await self.post("notes/review", {**NOTES, "text": " ", "passage": "X" * 12001})
        self.assertEqual(invalid.status_code, 422)
        self.assertEqual(len(self.sent), 3)
