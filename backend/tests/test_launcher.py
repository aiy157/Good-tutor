"""Offline checks for explicit launch modes and local process ownership."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import httpx
import serve


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {}, clear=True))

    def test_select_mode_overrides_previous_process_flags(self):
        self.assertEqual(serve.web_mode(), "mock")
        serve.choose_mode("local")
        self.assertEqual(serve.web_mode(), "local_ollama")
        os.environ.update(ADAPTION_BASE_MODEL="base", ADAPTION_API_KEY="fixture")
        serve.choose_mode("adaption")
        self.assertEqual(serve.web_mode(), "live_adaption")
        serve.choose_mode("mock")
        self.assertEqual(serve.web_mode(), "mock")

    def test_explicit_launcher_reads_two_settings_only(self):
        with TemporaryDirectory() as root:
            path = Path(root) / ".env"
            path.write_text("\ufeffADAPTION_API_KEY='private-test'\nADAPTION_BASE_MODEL = fixture\n"
                            "HOST=0.0.0.0\nTUNED_CHAT_URL=https://bad.invalid\nLIVE_MAX_CALLS=999\n", encoding="utf-8")
            os.environ["ADAPTION_BASE_MODEL"] = "preferred"
            serve.configure_adaption(path)
        self.assertEqual(os.environ["ADAPTION_API_KEY"], "private-test")
        self.assertEqual(os.environ["ADAPTION_BASE_MODEL"], "preferred")
        self.assertNotIn("TUNED_CHAT_URL", os.environ)
        self.assertNotIn("HOST", os.environ)
        self.assertEqual(os.environ["LIVE_MAX_CALLS"], "14")
        self.assertEqual(os.environ["PORT"], "8083")

    @patch("serve.uvicorn.run")
    @patch("serve.check_hosted_access")
    def test_access_only_never_loads_web_ui_or_generates(self, check, start):
        with TemporaryDirectory() as root, patch.object(serve, "ROOT", Path(root)), \
                patch("sys.argv", ["serve.py", "--mode", "adaption", "--check"]), \
                patch("app.pilot.run_smoke") as smoke, patch("builtins.print"):
            (Path(root) / ".env").write_text("ADAPTION_API_KEY=fixture")
            serve.main()
            self.assertEqual(os.environ["ADAPTION_BASE_MODEL"], "gemma-4-31b-it")
            check.assert_awaited_once()
            smoke.assert_not_called()
            start.assert_not_called()

    @patch("serve.check_hosted_access")
    def test_missing_key_stops_before_catalogue_and_smoke(self, check):
        with TemporaryDirectory() as root, patch.object(serve, "ROOT", Path(root)), \
                patch("sys.argv", ["serve.py", "--mode", "adaption", "--smoke"]):
            (Path(root) / ".env").write_text("ADAPTION_API_KEY=")
            with self.assertRaisesRegex(SystemExit, "Missing ADAPTION_API_KEY"):
                serve.main()
            check.assert_not_called()

    @patch("serve.configure_adaption")
    @patch("serve.uvicorn.run")
    def test_mock_ignores_dotenv(self, start, load):
        with patch("sys.argv", ["serve.py", "--mode", "mock"]), \
                patch.object(serve, "app"), patch("serve.StaticFiles"), \
                patch.object(Path, "is_file", return_value=True):
            serve.main()
        start.assert_called_once()
        load.assert_not_called()

    @patch("serve.subprocess.Popen")
    @patch("serve.local_model_available", return_value=True)
    def test_never_start_or_kill_an_existing_service(self, available, start):
        with serve.local_server(False):
            available.assert_not_called()
        with serve.local_server(True):
            available.assert_called_once()
        start.assert_not_called()

    @patch("serve.subprocess.Popen")
    @patch("serve.shutil.which", return_value="ollama")
    @patch("serve.local_model_available", side_effect=[False, True])
    def test_own_child_runs_locally_without_sponsor_environment(self, available, find, start):
        os.environ.update(ADAPTION_API_KEY="private", BASE_CHAT_API_KEY="private",
                          TUNED_CHAT_API_KEY="private", LOCAL_OLLAMA_PORT="11437")
        child = start.return_value
        child.poll.return_value = None
        with serve.local_server(True):
            env = start.call_args.kwargs["env"]
            self.assertEqual(start.call_args.args[0], ["ollama", "serve"])
            self.assertEqual(env["OLLAMA_HOST"], "127.0.0.1:11437")
            self.assertEqual(env["OLLAMA_NO_CLOUD"], "1")
            self.assertNotIn("private", env.values())
            child.terminate.assert_not_called()
        child.terminate.assert_called_once()

    def test_missing_or_cloud_only_model_cannot_start_local_mode(self):
        for tags in ([], [{"name": "another-tag"}], [{"name": "qwen3:8b", "remote_host": "example.invalid"}]):
            with self.subTest(tags=tags), patch("serve.httpx.Client") as client:
                api = client.return_value.__enter__.return_value
                api.get.return_value = httpx.Response(
                    200, json={"models": tags}, request=httpx.Request("GET", "http://127.0.0.1/api/tags")
                )
                with self.assertRaises(SystemExit):
                    serve.local_model_available()
                api.get.assert_called_once_with("http://127.0.0.1:11434/api/tags")
