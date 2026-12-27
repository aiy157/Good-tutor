"""Synthetic archive tests. No private checkpoint or model runtime required."""
import hashlib
from importlib.util import find_spec
import io
import json
from pathlib import Path
import struct
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

if __package__:
    from . import verify_adapter as adapter
else:
    import verify_adapter as adapter


CONFIG = {
    "base_model_name_or_path": "google/gemma-4-31B-it", "peft_type": "LORA", "task_type": "CAUSAL_LM",
    "r": 8, "lora_alpha": 8, "target_modules": ["v_proj", "q_proj"], "bias": "none",
    "use_dora": False, "use_rslora": False, "rank_pattern": {}, "alpha_pattern": {},
}
A = "base_model.model.model.layers.0.self_attn.q_proj.lora_A.weight"
B = A.replace("lora_A", "lora_B")


def tensors(*, shape=None, offsets=None, dtype="F32", a=2, b=1, name=B):
    header = json.dumps({
        "__metadata__": {"format": "pt"},
        name: {"shape": shape or [1, 1], "dtype": dtype, "data_offsets": offsets or [4, 8]},
        A: {"shape": [1, 1], "dtype": "F32", "data_offsets": [0, 4]},
    }).encode()
    return struct.pack("<Q", len(header)) + header + struct.pack("<ff", a, b)


class VerificationTests(unittest.TestCase):
    def test_config_and_projections(self):
        adapter._check_config(json.dumps(CONFIG))
        for change in ({"r": 4}, {"base_model_name_or_path": "other"}, {"lora_alpha": 16},
                       {"target_modules": ["v_proj", "k_proj"]}, {"rank_pattern": {"q_proj": 16}},
                       {"peft_type": "OTHER"}, {"auto_mapping": {"module": "custom"}}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                adapter._check_config(json.dumps({**CONFIG, **change}))
        shapes = adapter._shapes()
        self.assertEqual(len(shapes), 220)
        self.assertEqual(shapes[A], [8, 5376])
        self.assertEqual(shapes[B], [8192, 8])
        self.assertEqual(shapes[B.replace("q_proj", "v_proj")], [4096, 8])
        full = B.replace(".0.", ".59.")
        self.assertEqual(shapes[full], [16384, 8])
        self.assertNotIn(full.replace("q_proj", "v_proj"), shapes)

    @patch.object(adapter, "_shapes", return_value={A: [1, 1], B: [1, 1]})
    def test_safetensors_layout_and_values(self, _):
        self.assertEqual(adapter._check_tensors(tensors()), {
            "tensors": 2, "parameters": 2, "nonzero_b_matrices": 1,
        })
        for change in ({"shape": [1, 2]}, {"dtype": "F16"}, {"offsets": [2, 6]},
                       {"offsets": [5, 9]}, {"offsets": [4, 7]}, {"name": "other.lora_B.weight"},
                       {"a": float("nan")}, {"b": float("inf")}, {"b": -0.0}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                adapter._check_tensors(tensors(**change))
        for raw in (b"", tensors()[:-1], tensors() + b"extra", tensors().replace(b"lora_B", b"lora_A")):
            with self.assertRaises(ValueError):
                adapter._check_tensors(raw)

    def test_duplicate_or_linked_member_rejected(self):
        for kind in (tarfile.SYMTYPE, tarfile.LNKTYPE, tarfile.REGTYPE):
            with self.subTest(kind=kind):
                data = io.BytesIO()
                with tarfile.open(mode="w", fileobj=data) as archive:
                    first = adapter.CONFIG if kind == tarfile.REGTYPE else adapter.WEIGHTS
                    for name, member_type in ((first, tarfile.REGTYPE), ("./" + adapter.CONFIG, kind)):
                        item = tarfile.TarInfo(name)
                        item.type, item.size = member_type, 1
                        archive.addfile(item, io.BytesIO(b"x"))
                data.seek(0)
                with tarfile.open(mode="r|", fileobj=data) as archive, self.assertRaisesRegex(ValueError, "member"):
                    adapter._read_pair(archive)

    @unittest.skipUnless(find_spec("zstandard"), "Optional zstandard package is required for archives")
    @patch.object(adapter, "_shapes", return_value={A: [1, 1], B: [1, 1]})
    def test_digest_precedes_staging_and_only_the_verified_pair_survives(self, _):
        import zstandard

        tmp = Path(self.enterContext(TemporaryDirectory()))
        archive_path, record = tmp / "test.tar.zst", tmp / "record.json"
        self.enterContext(patch.object(adapter, "ARCHIVE", archive_path))
        self.enterContext(patch.object(adapter, "RECORD", record))
        payload = io.BytesIO()
        with tarfile.open(mode="w", fileobj=payload) as archive:
            for name, data in [
                ("./" + adapter.CONFIG, json.dumps(CONFIG).encode()), (adapter.WEIGHTS, tensors()),
                ("../escape.py", b"do not extract"), ("chat_template.jinja", b"unused"),
            ]:
                item = tarfile.TarInfo(name)
                item.size = len(data)
                archive.addfile(item, io.BytesIO(data))
        compressed = zstandard.ZstdCompressor().compress(payload.getvalue())
        record.write_text(json.dumps({
            "archive_sha256": hashlib.sha256(compressed).hexdigest(),
            "archive_bytes": len(compressed), "adapter_tensors": 2,
        }), encoding="utf-8")
        destination = tmp / "adapter"
        archive_path.write_bytes(b"x" + compressed[1:])
        with self.assertRaisesRegex(ValueError, "digest"):
            adapter.verify(stage=True)
        self.assertFalse(destination.exists())
        archive_path.write_bytes(compressed)
        self.assertFalse(adapter.verify()["staged"])
        self.assertFalse(destination.exists())
        self.assertTrue(adapter.verify(stage=True)["staged"])
        self.assertTrue(adapter.verify(stage=True)["staged"])
        self.assertEqual({p.name for p in destination.iterdir()}, {adapter.CONFIG, adapter.WEIGHTS})
        self.assertEqual((destination / adapter.WEIGHTS).read_bytes(), tensors())
        self.assertFalse((tmp / "escape.py").exists())
        (destination / adapter.CONFIG).write_bytes(b"keep")
        with self.assertRaisesRegex(ValueError, "differs"):
            adapter.verify(stage=True)
        self.assertEqual((destination / adapter.CONFIG).read_bytes(), b"keep")
