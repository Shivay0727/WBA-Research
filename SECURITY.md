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
