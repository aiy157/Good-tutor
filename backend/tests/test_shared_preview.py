"""Cross-worker checks using only local provider doubles."""
import os
import secrets
import unittest
from unittest.mock import AsyncMock, patch

from backend.app import live
from backend.app.schemas import Confirmation, Teaching


class SharedPreviewTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {
            "BLANKSLATE_PREVIEW_SECRET": secrets.token_urlsafe(32),
        }))
        self.clock = self.enterContext(patch.object(live, "time"))
        self.issued = 1_800_000_000
        self.clock.time.return_value = self.issued
        self.model = self.enterContext(patch.object(live, "complete", new_callable=AsyncMock))
        self.model.return_value = '{"rule":"equal","quotes":["Add both averages","divide by two"]}'

    async def preview(self):
        lesson = Teaching(topic="average", text="Add both averages, then divide by two.")
        result = await live.interpret_live(lesson)
        self.model.reset_mock()
        return Confirmation(**lesson.model_dump(), proof=result.proof, rule=result.rule)

    async def test_another_worker_can_verify_shared_preview(self):
        self.assertTrue(live.shared_preview_configured())
        lesson = await self.preview()
        with patch.object(live, "_PREVIEW_KEY", secrets.token_bytes(32)):
            verified = live.validate_preview(lesson)
            self.assertEqual(verified.beliefs[1].quote, "divide by two")
        self.model.assert_not_awaited()

    async def test_rotation_rejects_old_proof_without_inference(self):
        lesson = await self.preview()
        os.environ["BLANKSLATE_PREVIEW_SECRET"] = secrets.token_urlsafe(32)
        with self.assertRaises(live.PreviewError):
            await live.exam_live(lesson)
        self.model.assert_not_awaited()

    async def test_expiry_and_worker_clock_skew(self):
        lesson = await self.preview()
        for offset in (-5, 0, 1799):
            self.clock.time.return_value = self.issued + offset
            live.validate_preview(lesson)
        for offset in (-6, 1800, 1801):
            self.clock.time.return_value = self.issued + offset
            with self.assertRaises(live.PreviewError):
                live.validate_preview(lesson)
        self.model.assert_not_awaited()

    async def test_local_key_only_used_if_setting_absent(self):
        del os.environ["BLANKSLATE_PREVIEW_SECRET"]
        self.assertFalse(live.shared_preview_configured())
        lesson = await self.preview()
        live.validate_preview(lesson)
        with patch.object(live, "_PREVIEW_KEY", secrets.token_bytes(32)):
            with self.assertRaises(live.PreviewError):
                live.validate_preview(lesson)
        for invalid in ("", "x" * 31, "x" * 32 + " ", "x" * 32 + "\n", "ก" * 32):
            os.environ["BLANKSLATE_PREVIEW_SECRET"] = invalid
            self.assertFalse(live.shared_preview_configured())
            with self.assertRaises(live.PreviewError):
                live.validate_preview(lesson)
        self.model.assert_not_awaited()
