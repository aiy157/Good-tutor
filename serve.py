"""Serve the built UI and API on a single origin. Optional local Ollama lifecycle."""
import argparse
import asyncio
from contextlib import contextmanager
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import httpx
import uvicorn
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))
from app.main import app
from app.provider import (
    OLLAMA_MODEL, ProviderError, check_hosted_access, enable_google_dns,
    load_hosted_credentials, ollama_origin, web_mode,
)

DIST = ROOT / "frontend" / "dist"


def choose_mode(mode: str) -> None:
    for selection, variable in (("mock", "MOCK_MODE"), ("local", "LOCAL_OLLAMA_MODE"),
                                ("adaption", "LIVE_ADAPTION_MODE")):
        os.environ[variable] = "true" if selection == mode else "false"


def configure_adaption(path: Path) -> None:
    """Local opt-in only. Never execute a dotenv file or import arbitrary settings."""
    if os.getenv("HOST", "127.0.0.1") not in ("127.0.0.1", "localhost", "::1"):
        raise ProviderError("Use a loopback HOST for the supervised Adaption launcher.")
    load_hosted_credentials(path)
    os.environ.setdefault("LIVE_MAX_CALLS", "14")
    os.environ.setdefault("PORT", "8083")


def local_model_available() -> bool:
    try:
        with httpx.Client(trust_env=False, timeout=5, follow_redirects=False) as client:
            response = client.get(ollama_origin() + "/api/tags")
        response.raise_for_status()
        tags = response.json()["models"]
        if any(tag["name"] == OLLAMA_MODEL and not tag.get("remote_host") for tag in tags):
            return True
    except httpx.ConnectError:
        return False
    except (httpx.HTTPError, TypeError, KeyError, ValueError, AttributeError):
        raise SystemExit("Could not verify the local Ollama service and model.") from None
    raise SystemExit("Missing local qwen3:8b. Install it in Ollama before starting local mode.")


@contextmanager
def local_server(enabled: bool):
    if not enabled or local_model_available():
        yield
        return
    binary = shutil.which("ollama")
    if not binary:
        raise SystemExit("Ollama is not installed or not on PATH.")
    environment = {k: v for k, v in os.environ.items()
                   if not k.upper().startswith(("ADAPTION_", "BASE_CHAT_", "TUNED_CHAT_"))}
    environment.update(OLLAMA_HOST=ollama_origin().removeprefix("http://"),
                       OLLAMA_NO_CLOUD="1", OLLAMA_NUM_PARALLEL="1")
    process = subprocess.Popen([binary, "serve"], env=environment,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        deadline = time.monotonic() + 60
        while not local_model_available():
            if process.poll() is not None or time.monotonic() > deadline:
                raise SystemExit("Ollama could not start on its loopback port.")
            time.sleep(0.5)
        yield
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=10)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("mock", "local", "adaption"),
                        help="Override the process mode flags for this launch only.")
    parser.add_argument("--google-dns", action="store_true",
                        help="Use Google Public DNS over HTTPS for the Adaption API hostname only.")
    checks = parser.add_mutually_exclusive_group()
    checks.add_argument("--check", action="store_true",
                        help="Check Adaption hosted model grants and exit without inference.")
    checks.add_argument("--smoke", action="store_true",
                        help="Check access, run up to five billable synthetic Adaption calls and exit.")
    args = parser.parse_args()
    if (args.check or args.smoke or args.google_dns) and args.mode != "adaption":
        parser.error("--check, --smoke and --google-dns require --mode adaption")
    if args.mode:
        choose_mode(args.mode)
    try:
        if args.mode == "adaption":
            configure_adaption(ROOT / ".env")
            if args.google_dns:
                enable_google_dns()
        selected = web_mode()
        if args.mode == "adaption":
            asyncio.run(check_hosted_access())
            print("Configured Adaption hosted model access confirmed.")
            if args.check:
                return
            if args.smoke:
                from app.pilot import run_smoke
                asyncio.run(run_smoke(ROOT / ".test-output"))
                print("Synthetic Adaption web smoke passed.")
                return
    except ProviderError as exc:
        raise SystemExit(str(exc)) from None
    if not (DIST / "index.html").is_file():
        raise SystemExit("Build the UI first with npm run build --prefix frontend")
    app.mount("/", StaticFiles(directory=DIST, html=True), name="web")
    with local_server(selected == "local_ollama"):
        uvicorn.run(app, host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "8080")), access_log=False)


if __name__ == "__main__":
    main()
