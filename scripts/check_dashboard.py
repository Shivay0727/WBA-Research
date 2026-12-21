"""Optional browser smoke check, using an isolated temporary Chrome profile."""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def main(browser):
    html = (ROOT / "artifacts/evidence/dashboard.html").read_text()
    js = (ROOT / "reports/smoke.js").read_text()
    with tempfile.TemporaryDirectory() as folder:
        page = Path(folder) / "check.html"
        page.write_text(html.replace("</html>", "<script>" + js + "</script></html>"))
        run = subprocess.run([browser, "--headless", "--disable-background-networking",
                              "--no-first-run", "--disable-extensions", "--disable-sync",
                              "--user-data-dir=" + str(Path(folder) / "profile"),
                              "--dump-dom", page.as_uri()], capture_output=True, timeout=45)
        if run.returncode or b'<body data-smoke="passed">' not in run.stdout:
            raise RuntimeError("Browser smoke check failed: " + run.stderr.decode()[-500:])
    print("Browser smoke checks passed")


if __name__ == "__main__":
    main(sys.argv[1])
