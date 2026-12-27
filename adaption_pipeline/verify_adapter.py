"""Offline verification of Filo's private Gemma adapter. Use --stage for a PEFT directory."""
import argparse
from array import array
import hashlib
import json
import math
from pathlib import Path
import sys
import tarfile
from tempfile import TemporaryDirectory


HERE = Path(__file__).resolve().parent
RECORD = HERE / "evidence" / "gemma-checkpoint.json"
ARCHIVE = HERE.parent / ".test-output" / "gemma-sft" / "Filo-Gemma-LoRA.tar.zst"
PARENT = "google/gemma-4-31B-it"
CONFIG = "adapter_config.json"
WEIGHTS = "adapter_model.safetensors"
PREFIX = "base_model.model.model.layers."


def _unique(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("Duplicate JSON key")
    return result


def _check_config(raw):
    config = json.loads(raw, object_pairs_hook=_unique)
    expected = {
        "base_model_name_or_path": PARENT, "peft_type": "LORA", "task_type": "CAUSAL_LM",
        "r": 8, "lora_alpha": 8, "bias": "none", "use_dora": False, "use_rslora": False,
        "rank_pattern": {}, "alpha_pattern": {}, "revision": None, "auto_mapping": None,
    }
    if not isinstance(config, dict) or any(config.get(k) != v for k, v in expected.items()):
        raise ValueError("Unexpected Gemma parent or LoRA settings")
    if config.get("target_modules") not in (["v_proj", "q_proj"], ["q_proj", "v_proj"]):
        raise ValueError("Expected only q_proj and v_proj")


def _shapes():
    # Gemma 4 31B shares K/V on every sixth (full attention) layer.
    shapes = {}
    for layer in range(60):
        full = layer % 6 == 5
        projections = {"q_proj": 16384} if full else {"q_proj": 8192, "v_proj": 4096}
        for projection, width in projections.items():
            key = f"{PREFIX}{layer}.self_attn.{projection}."
            shapes[key + "lora_A.weight"] = [8, 5376]
            shapes[key + "lora_B.weight"] = [width, 8]
    return shapes


def _check_tensors(raw):
    length = int.from_bytes(raw[:8], "little")
    if not 0 < length <= 1024 * 1024 or 8 + length > len(raw) or raw[8:9] != b"{":
        raise ValueError("Invalid safetensors header length or format")
    header = json.loads(raw[8:8 + length], object_pairs_hook=_unique)
    expected = _shapes()
    if header.pop("__metadata__", None) != {"format": "pt"} or header.keys() != expected.keys():
        raise ValueError("Unexpected PEFT tensor names or metadata")
    data = memoryview(raw)[8 + length:]
    intervals = []
    for name, shape in expected.items():
        entry = header[name]
        if not isinstance(entry, dict) or entry.get("dtype") != "F32" or entry.get("shape") != shape:
            raise ValueError(f"Wrong dtype or shape for {name}")
        offsets = entry.get("data_offsets")
        if (not isinstance(offsets, list) or len(offsets) != 2
                or any(type(n) is not int for n in offsets + entry["shape"])
                or offsets[1] - offsets[0] != 4 * math.prod(shape)):
            raise ValueError(f"Invalid offsets or dimensions for {name}")
        intervals.append((*offsets, name))
    cursor = nonzero_b = 0
    for start, end, name in sorted(intervals):
        if start != cursor or end > len(data):
            raise ValueError("Gaps, overlaps or truncated tensor data")
        values = array("f")
        values.frombytes(data[start:end])
        if sys.byteorder != "little":
            values.byteswap()
        if not all(map(math.isfinite, values)):
            raise ValueError(f"Nonfinite weights in {name}")
        if name.endswith(".lora_B.weight") and any(values):
            nonzero_b += 1
        cursor = end
    if cursor != len(data) or not nonzero_b:
        raise ValueError("Trailing bytes or all LoRA B matrices are zero")
    return {"tensors": len(header), "parameters": cursor // 4, "nonzero_b_matrices": nonzero_b}


def _read_pair(archive):
    # Archive members never supply filesystem paths. Ignore trainer files, templates and tokenizers.
    files = {}
    for member in archive:
        name = member.name.removeprefix("./")
        if name not in (CONFIG, WEIGHTS):
            continue
        limit = 64 * 1024 if name == CONFIG else 48 * 1024 * 1024
        if name in files or not member.isfile() or not 0 < member.size <= limit:
            raise ValueError(f"Invalid or duplicate archive member {name}")
        files[name] = archive.extractfile(member).read()
    if files.keys() != {CONFIG, WEIGHTS}:
        raise ValueError("Incomplete adapter archive")
    return files


def _stage(destination, files):
    if destination.is_symlink():
        raise ValueError("Refusing a linked destination")
    if destination.exists():
        if (not destination.is_dir() or {p.name for p in destination.iterdir()} != files.keys()
                or any(p.is_symlink() or not p.is_file() or p.read_bytes() != files[p.name]
                       for p in destination.iterdir())):
            raise ValueError("Existing adapter directory differs. Nothing overwritten.")
        return
    with TemporaryDirectory(dir=destination.parent) as tmp:
        staging = Path(tmp) / "adapter"
        staging.mkdir(mode=0o700)
        for name in (CONFIG, WEIGHTS):
            (staging / name).write_bytes(files[name])
        staging.rename(destination)


def verify(*, stage=False):
    import zstandard

    record = json.loads(RECORD.read_bytes())
    with ARCHIVE.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if digest != record["archive_sha256"] or ARCHIVE.stat().st_size != record["archive_bytes"]:
            raise ValueError("Archive does not match the published Gemma checkpoint digest and size")
        stream.seek(0)
        with zstandard.ZstdDecompressor().stream_reader(stream) as reader, \
                tarfile.open(mode="r|", fileobj=reader) as archive:
            files = _read_pair(archive)
    _check_config(files[CONFIG])
    counts = _check_tensors(files[WEIGHTS])
    if counts["tensors"] != record["adapter_tensors"]:
        raise ValueError("Tensor count differs from checkpoint record")
    if stage:
        _stage(ARCHIVE.parent / "adapter", files)
    return {
        "archive_sha256": digest, "base_model": PARENT, "rank": 8, "alpha": 8,
        "key_prefix": PREFIX, "dtype": "F32", **counts, "staged": stage,
        "files": {name: {"bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest()}
                  for name, blob in files.items()},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", action="store_true", help="Stage only config and weights after verification.")
    args = parser.parse_args()
    try:
        print(json.dumps(verify(stage=args.stage), indent=2))
    except (ImportError, ValueError, OSError, tarfile.TarError) as exc:
        parser.exit(1, f"Verification failed: {exc}\n")
