"""Optional browser smoke check, using an isolated temporary Chrome profile."""
from pathlib import Path
if __package__:
    from .local_runtime import browser_dom
else:
    from local_runtime import browser_dom
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def main(browser):
    html = (ROOT / "artifacts/evidence/dashboard.html").read_text()
    js = (ROOT / "reports/smoke.js").read_text()
    with tempfile.TemporaryDirectory() as folder:
        page = Path(folder) / "check.html"
        page.write_text(html.replace("</html>", "<script>" + js + "</script></html>"))
        dom = browser_dom(browser, folder, page)
        if b'<body data-smoke="passed">' not in dom:
            raise RuntimeError("Browser smoke check failed")
    print("Browser smoke checks passed")


if __name__ == "__main__":
    main(sys.argv[1])
