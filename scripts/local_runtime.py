"""Execution boundary for fixed local experiments and public study downloads."""
import hashlib
import os
from pathlib import Path
from random import Random
import subprocess  # nosec B404
import sys
import tempfile
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
BROWSERS = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
)


def simulation_rng(seed: int) -> Random:
    """Preserve the published deterministic trial sequences. Never use for secrets."""
    if type(seed) is not int:
        raise TypeError("Trial seeds must be integers")
    return Random(seed)  # nosec B311


def _execute(argv, *, timeout, capture=False):
    if not Path(argv[0]).is_absolute() or argv[0] not in (sys.executable, "/usr/bin/curl", *BROWSERS):
        raise ValueError("Unexpected executable")
    # Build from scratch. Never forward caller credentials, proxies or loader settings.
    with tempfile.TemporaryDirectory(prefix="wba-") as home:
        env = {"HOME": home, "TMPDIR": home, "PATH": "/usr/bin:/bin", "LANG": "C"}
        if argv[0] == sys.executable:
            env.update(
                PYTHONPATH=os.pathsep.join((str(ROOT), str(ROOT / "scripts"))),
                PYTHONNOUSERSITE="1",
                PYTHONUTF8="1",
            )
        return subprocess.run(  # nosec B603
            argv, cwd=ROOT, check=True, shell=False, timeout=timeout,
            stdin=subprocess.DEVNULL, capture_output=capture, env=env,
        )


def stage(name, *args):
    if not name.isidentifier() or not (ROOT / "scripts" / (name + ".py")).is_file():
        raise ValueError("Unknown project stage")
    if args not in ((), ("events",), ("--download",), ("--safeguards",)):
        raise ValueError("Unexpected stage arguments")
    _execute([sys.executable, "-m", "scripts." + name, *args], timeout=3600)


def test_suite(folder):
    if folder not in ("tests", "integration_tests"):
        raise ValueError("Unknown test suite")
    _execute([sys.executable, "-m", "unittest", "discover", "-s", folder, "-v"], timeout=600)


def browser_dom(browser, folder, page):
    if browser not in BROWSERS:
        raise ValueError("Select a supported system Chrome or Chromium installation")
    return _execute([browser, "--headless", "--disable-background-networking",
                     "--no-first-run", "--disable-extensions", "--disable-sync",
                     "--user-data-dir=" + str(Path(folder) / "profile"),
                     "--dump-dom", page.as_uri()], capture=True, timeout=45).stdout


def download(url, path, expected=None):
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.netloc not in ("data.transportation.gov", "raw.githubusercontent.com"):
        raise ValueError("Unexpected study URL")
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        tmp = Path(folder) / "download"
        _execute(["/usr/bin/curl", "-q", "--proto", "=https", "--max-time", "300",
                  "-fsS", "--retry", "2", "-o", str(tmp), "--", url], timeout=960)
        if expected and hashlib.sha256(tmp.read_bytes()).hexdigest() != expected:
            raise ValueError("Source checksum mismatch")
        tmp.replace(path)
