"""Offline checks of the local execution and service boundaries."""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from scripts import local_runtime as runtime
from service.app import app


class BoundaryTests(unittest.TestCase):
    def test_child_environment(self):
        sentinel = "parent-only-marker"
        keys = ("AWS_SESSION_TOKEN", "GITHUB_TOKEN", "HTTPS_PROXY", "PYTHONPATH",
                "PYTHONHOME", "LD_PRELOAD", "HOME", "PATH", "UNEXPECTED_VALUE")
        with patch.dict(os.environ, dict.fromkeys(keys, sentinel)):
            result = runtime._execute(
                [sys.executable, "-c",
                 "import os; print(any('parent-only-marker' in v for v in os.environ.values()))"],
                timeout=10, capture=True,
            )
        self.assertEqual(result.stdout.strip(), b"False")

    def test_external_tool_environment(self):
        with patch.object(runtime.subprocess, "run") as run:
            for executable in ("/usr/bin/curl", *runtime.BROWSERS):
                runtime._execute([executable], timeout=5)
                env = run.call_args.kwargs["env"]
                self.assertEqual(set(env), {"HOME", "TMPDIR", "PATH", "LANG"})
                self.assertEqual(env["PATH"], "/usr/bin:/bin")
                self.assertEqual(env["TMPDIR"], env["HOME"])
                self.assertFalse(Path(env["HOME"]).exists())

    def test_peer_address(self):
        with TestClient(app, base_url="http://localhost", client=("192.0.2.7", 5010)) as c:
            self.assertEqual(c.get("/health").status_code, 403)

    def test_host_and_origin(self):
        with TestClient(app, base_url="http://localhost", client=("127.0.0.1", 5010)) as c:
            self.assertEqual(c.get("/docs", headers={"Origin": "http://localhost"}).status_code, 200)
            self.assertEqual(c.get("/health", headers={"Host": "other.invalid"}).status_code, 400)
            self.assertEqual(c.get("/health", headers={"Origin": "https://other.invalid"}).status_code, 403)

    def test_trial_seed(self):
        self.assertEqual(runtime.simulation_rng(42).random(), 0.6394267984578837)
        with self.assertRaises(TypeError):
            runtime.simulation_rng(None)

    def test_reject_before_execution(self):
        with patch.object(runtime, "_execute") as execute:
            with self.assertRaises(ValueError):
                runtime.stage("../run_system")
            with self.assertRaises(ValueError):
                runtime.stage("run_system", "unexpected")
            with self.assertRaises(ValueError):
                runtime.browser_dom("unknown", ".", Path("page.html"))
            for url in ["http://data.transportation.gov/", "https://other.invalid/"]:
                with self.assertRaises(ValueError):
                    runtime.download(url, Path("sample.csv"))
            execute.assert_not_called()
