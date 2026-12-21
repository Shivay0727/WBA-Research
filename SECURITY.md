# Local security and privacy

WBA is for offline research. Keep FastAPI and Streamlit on loopback. Do not
publish them through a tunnel or reverse proxy. The demo has no user
authentication. Never connect it to vehicle controls.

Use only public study inputs from the documented sources. The downloader
requires HTTPS. The 100-Car files are checked against pinned SHA-256 values.
NGSIM records a digest for provenance. Inspect unexpected changes before use.
Treat HTML reports and model files as trusted local build outputs only.

Keep raw data, generated reports, MLflow logs, credentials, virtual environments
and personal notes out of Git. Before pushing, review staged files and author
metadata, run secret scanning, audit dependencies and run the test suite.
Ignore patterns alone cannot protect already tracked files. GitHub records
the account performing a push independently of Git author metadata.

Report concerns privately to the repository owner. Include the affected
revision and a redacted description. Never include tokens, real driver data
or device identifiers. Revoke exposed credentials before cleaning history.

## Reviewed scanner decisions

The pipeline runs Bandit across application and test code at all severity
levels. Three line-specific exceptions in `scripts/local_runtime.py` remain
visible with `bandit --ignore-nosec -r scripts service dashboard tests integration_tests`.

- B311 preserves seeded experiment and bootstrap draws. The function requires
  an integer seed and must never generate credentials.
- B404 and B603 cover the subprocess import and one execution boundary.
  It runs the current interpreter, system curl or a supported browser by
  absolute path, without a shell. Only run from a trusted local checkout.
  The browser check supports system Chrome on macOS and Chrome or Chromium
  under /usr/bin on Linux.

The API checks peer address, Host and browser origin. Disable proxy headers.
Use the native loopback server for interactive work. The isolated container
has no external network interface and no published port. In CI, the image
scan fails for any fixable finding or any high or critical finding.
