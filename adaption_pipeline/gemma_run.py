"""One explicitly requested Student SFT run. No training on ordinary status checks."""
import argparse
import asyncio
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

import httpx
from adaption import AsyncAdaption

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.hosted_dns import HostedDNS
from backend.app.provider import load_hosted_credentials

MODEL = "google/gemma-4-31B-it"
HASH = "848c23fab20822ae0482341b6c8f7c17162a80f7d12e9c8a7e6131c1dbeeab35"
NAME = "BlankSlate-Filo-" + HASH[:16]
OUT = ROOT / ".test-output" / "gemma-sft"
STATE = OUT / "run.json"
MAPPING = {"prompt": "prompt", "completion": "completion"}


def save(data):
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")
    tmp.replace(STATE)


async def execute(client, action):
    csv = OUT / "train.csv"
    if not csv.is_file() or sha256(csv.read_bytes()).hexdigest() != HASH:
        raise SystemExit("Generate and verify the frozen synthetic training CSV first.")
    state = json.loads(STATE.read_bytes()) if STATE.exists() else {"sha256": HASH}
    if state.get("sha256") != HASH:
        raise SystemExit("Local run state mismatch.")
    if "dataset_id" not in state:
        matches = [d async for d in client.datasets.list(q=NAME) if d.name == NAME]
        if len(matches) > 1:
            raise SystemExit("Multiple datasets. Reconcile in dashboard.")
        if matches:
            dataset = matches[0]
        elif action == "upload":
            dataset = await client.datasets.upload_file(csv, name=NAME, processing_mode="raw",
                                                        column_mapping=MAPPING)
        else:
            raise SystemExit("No matching dataset. Upload first.")
        state["dataset_id"] = dataset.dataset_id
        save(state)
    dataset_id = state["dataset_id"]
    info = await client.datasets.get_status(dataset_id)
    if info.status in ("pending", "running") and action == "upload":
        info = await client.datasets.wait_for_completion(dataset_id, timeout=180)
    print("Dataset", info.status, "rows", info.row_count, flush=True)
    if info.status != "succeeded" or info.row_count != 10800:
        raise SystemExit("Do not start a job before all rows have been processed.")
    if "run_id" not in state:
        runs = [item async for item in client.autoscientist.list(dataset_id=dataset_id)]
        if len(runs) > 1:
            raise SystemExit("Multiple experiments found. Inspect before proceeding.")
        if runs:
            state["run_id"] = runs[0].id
            save(state)
        else:
            rec = await client.autoscientist.recommend_hyperparams(dataset_id=dataset_id, model=MODEL)
            if rec.model != MODEL:
                raise SystemExit("Unexpected training parent.")
            print("Recommended", rec.model, rec.hyperparams.model_dump(exclude_none=True), flush=True)
            if action != "launch":
                return
            if state.get("launch_requested"):
                raise SystemExit("Creation uncertain. Reconcile in dashboard. No automatic retry.")
            state["launch_requested"] = True
            save(state)
            run = await client.autoscientist.create(
                dataset_id=dataset_id, model=MODEL, training_method="instruction",
                data_format="chat", column_mapping=MAPPING, max_iterations=1,
                augmentation_domain_rows=0, augmentation_general_rows=0,
                hyperparams={"training_type": "lora", "n_epochs": 1, "train_on_inputs": False},
                idempotency_key=NAME,
            )
            state["run_id"] = run.id
            save(state)
    run = await client.autoscientist.get(state["run_id"])
    if run.model != MODEL or run.dataset_id != dataset_id or run.max_iterations != 1:
        raise SystemExit("Run scope mismatch. Inspect the existing run.")
    state["result"] = run.model_dump(mode="json", include={
        "status", "model", "created_at", "completed_at", "training_method", "iterations_completed",
        "max_iterations", "target_win_rate", "best_win_rate", "download_available", "best_hyperparams", "column_mapping",
    })
    save(state)
    print(json.dumps(state["result"]))


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("upload", "launch", "status"), default="status", nargs="?")
    parser.add_argument("--google-dns", action="store_true")
    args = parser.parse_args()
    load_hosted_credentials(ROOT / ".env")
    key = os.environ["ADAPTION_API_KEY"]
    hooks = {"request": [HostedDNS()]} if args.google_dns else {}
    async with httpx.AsyncClient(trust_env=False, follow_redirects=False, event_hooks=hooks) as http:
        async with AsyncAdaption(api_key=key, base_url="https://api.prod.adaptionlabs.ai",
                                 http_client=http, max_retries=0, timeout=60) as client:
            await execute(client, args.action)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as exc:
        # Never print URLs from upload redirects or full provider responses.
        print(type(exc).__name__, getattr(exc, "status_code", ""))
        message = getattr(exc, "body", None)
        if isinstance(message, dict):
            detail = message.get("message", message.get("detail"))
            if isinstance(detail, str) and "http" not in detail and os.environ.get("ADAPTION_API_KEY", "") not in detail:
                print(detail[:280])
        sys.exit(1)
