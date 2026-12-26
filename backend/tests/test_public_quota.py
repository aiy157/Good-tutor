"""Public lesson contract with in-memory stand-ins for both external services."""
import asyncio
from collections import deque
import json
import os
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import httpx

from backend.app import provider, public_quota as quota
from backend.app.main import app
from backend.tests.test_provider import LIVE, NOTES, SUPPORTED, TEACH, chat


class PrivateStore:
    """List may be stale. An existing slot can never be created twice."""

    class BlobError(Exception):
        status_code = 409

    def __init__(self):
        self.paths = set()
        self.prefixes = []
        self.writes = []

    async def query_blobs(self, *, prefix, page_size):
        self.prefixes.append(prefix)
        for name in self.paths.copy():
            if name.startswith(prefix):
                yield SimpleNamespace(pathname=name)

    async def put_blob(self, path, data, *, access, add_random_suffix, allow_overwrite):
        self.writes.append((path, data, access, add_random_suffix, allow_overwrite))
        await asyncio.sleep(0)  # let other workers compete for the same slot
        if path in self.paths:
            raise self.BlobError()
        self.paths.add(path)
        return SimpleNamespace(pathname=path)


class PublicQuotaTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.enterContext(patch.dict(os.environ, {
            **LIVE, "BLANKSLATE_PREVIEW_SECRET": "test-only-" * 4,
            "BLOB_STORE_ID": "test-store", "VERCEL_OIDC_TOKEN": "test-token",
        }, clear=True))
        self.enterContext(patch.object(app.state, "public_live", True, create=True))
        self.store = PrivateStore()
        self.enterContext(patch.object(quota, "_full_day", None))
        self.enterContext(patch.dict(sys.modules, {"vercel": SimpleNamespace(blob=self.store)}))
        self.clock = self.enterContext(patch.object(quota, "time"))
        self.clock.time.return_value = quota.DAY + 100
        self.client = await self.enterAsyncContext(httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url=quota.ORIGIN, trust_env=False,
            headers={"X-Lesson-Mode": "live_adaption", "Origin": quota.ORIGIN,
                     "X-Vercel-Forwarded-For": "192.0.2.5"},
        ))
        self.replies = deque()
        self.sent = []

        def respond(request):
            self.sent.append(request)
            self.assertTrue(self.replies, "Unexpected inference request")
            return self.replies.popleft()

        # Keep the actual call-budget context and mock the outbound HTTP boundary.
        client_class = httpx.AsyncClient
        self.enterContext(patch.object(provider.httpx, "AsyncClient", side_effect=lambda **kw:
                                       client_class(transport=httpx.MockTransport(respond), **kw)))

    async def notes(self, ip="192.0.2.5"):
        return await self.client.post("/api/notes/review", json=NOTES,
                                      headers={"X-Vercel-Forwarded-For": ip})

    async def test_live_actions_each_claim_one_private_pair_without_lesson_data(self):
        student = chat(json.dumps({"status": "ANSWER", "answer": "70", "steps": [
            {"text": "80 + 60", "ids": ["B1"]}, {"text": "140 / 2", "ids": ["B2"]},
        ]}))
        self.replies.extend([
            chat('{"rule":"equal","quotes":["Add both averages","divide by two"]}'),
            student, student, chat('{"faithful":true,"feedback":"Check how the groups differ."}'),
            chat(json.dumps(SUPPORTED)),
        ])
        health = await self.client.get("/api/health")
        self.assertEqual(health.json()["mode"], "live_adaption")
        self.assertFalse(self.store.prefixes)
        preview = await self.client.post("/api/interpret", json=TEACH)
        exam = await self.client.post("/api/exam", json={
            **TEACH, "rule": "equal", "proof": preview.json()["proof"],
        })
        self.assertEqual(exam.json()["blamedId"], "B2")
        self.assertEqual((await self.notes()).json(), SUPPORTED)
        self.assertEqual(len(self.sent), 5)
        self.assertEqual(len(self.store.paths), 6)
        for path, *options in self.store.writes:
            self.assertEqual(options, [b"1", "private", False, False])
        for marker in ["192.0.2.5", TEACH["text"], NOTES["text"], "Private-marker",
                       preview.json()["proof"], os.environ["BLANKSLATE_PREVIEW_SECRET"]]:
            self.assertNotIn(marker, repr(self.store.prefixes + self.store.writes))

    async def test_practice_is_explicit_and_works_without_storage(self):
        del os.environ["BLOB_STORE_ID"]
        self.assertEqual((await self.client.get("/api/health")).status_code, 503)
        self.assertEqual((await self.notes()).status_code, 503)
        self.assertEqual((await self.client.get("/api/health?practice=1")).json()["mode"], "mock")
        mock = {"X-Lesson-Mode": "mock"}
        preview = await self.client.post("/api/interpret", json=TEACH, headers=mock)
        self.assertEqual(preview.json()["rule"], "equal")
        exam = await self.client.post("/api/exam", json={**TEACH, "rule": "equal"}, headers=mock)
        self.assertEqual(exam.json()["blamedId"], "B2")
        self.assertEqual((await self.client.post("/api/notes/review", json=NOTES, headers=mock)).status_code, 503)
        self.assertFalse(self.store.prefixes or self.sent)

    async def test_invalid_requests_stop_before_quota(self):
        for path, data, headers, status in [
            ("exam", {**TEACH, "rule": "equal", "proof": "bad"}, {}, 409),
            ("interpret", {**TEACH, "extra": True}, {}, 422),
            ("notes/review", NOTES, {"Origin": "https://other.invalid"}, 403),
            ("notes/review", NOTES, {"X-Vercel-Forwarded-For": "unknown", "X-Forwarded-For": "192.0.2.8"}, 503),
        ]:
            result = await self.client.post("/api/" + path, json=data, headers=headers)
            self.assertEqual(result.status_code, status)
        self.assertFalse(self.store.prefixes or self.sent)

    async def test_empty_exam_needs_no_paid_slot(self):
        self.replies.append(chat('{"rule":"unknown","quotes":[]}'))
        preview = await self.client.post("/api/interpret", json=TEACH)
        result = await self.client.post("/api/exam", json={
            **TEACH, "rule": "unknown", "proof": preview.json()["proof"],
        })
        self.assertEqual(result.json()["diagnosis"], "stuck")
        self.assertEqual(len(self.store.paths), 2)
        self.assertEqual(len(self.sent), 1)

    async def test_ambiguous_write_fails_closed_and_hides_storage_errors(self):
        with patch.object(self.store, "put_blob", side_effect=TimeoutError("private endpoint")):
            result = await self.notes()
        self.assertEqual(result.status_code, 503)
        self.assertNotIn("private endpoint", result.text)
        self.assertFalse(self.sent)

    async def test_visitor_network_rotation_and_shared_day_reset(self):
        self.replies.extend(chat(json.dumps(SUPPORTED)) for _ in range(4))
        with patch.object(quota, "NETWORK_LIMIT", 1), patch.object(quota, "DAILY_LIMIT", 3):
            self.assertEqual((await self.notes("2001:db8::5")).status_code, 200)
            blocked = await self.notes("2001:db8::6")
            self.assertEqual(blocked.status_code, 429)
            self.assertEqual(int(blocked.headers["Retry-After"]), quota.WINDOW - 100)
            self.assertEqual(blocked.headers["Cache-Control"], "no-store")
            self.assertEqual((await self.notes()).status_code, 200)
            self.assertEqual((await self.notes("::ffff:192.0.2.5")).status_code, 429)
            self.clock.time.return_value += quota.WINDOW
            self.assertEqual((await self.notes()).status_code, 200)
            writes = len(self.store.writes)
            blocked = await self.notes("192.0.2.9")
            self.assertEqual(blocked.status_code, 429)
            self.assertEqual(int(blocked.headers["Retry-After"]), quota.DAY - quota.WINDOW - 100)
            self.assertEqual(len(self.store.writes), writes)
            reads = len(self.store.prefixes)
            self.assertEqual((await self.notes("192.0.2.10")).status_code, 429)
            self.assertEqual(len(self.store.prefixes), reads)
            self.clock.time.return_value = 2 * quota.DAY
            self.assertEqual((await self.notes()).status_code, 200)
        self.assertEqual(len(self.sent), 4)

    async def test_concurrent_workers_cannot_spend_the_last_slot_twice(self):
        self.replies.append(chat(json.dumps(SUPPORTED)))
        with patch.object(quota, "DAILY_LIMIT", 1):
            results = await asyncio.gather(*(self.notes(f"192.0.2.{i}") for i in range(1, 7)))
        self.assertCountEqual([r.status_code for r in results], [200] + [429] * 5)
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(len([p for p in self.store.paths if "/day/" in p]), 1)
