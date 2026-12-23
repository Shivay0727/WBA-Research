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

## Child process environment

The project launcher builds a fresh environment for each Python stage, test
suite, browser check and study download. It provides a fixed system PATH,
a locale and temporary home and scratch directories. Python also receives
project import paths, UTF-8 mode and disabled user site packages. The dashboard
launcher starts Streamlit with the same restrictions. Shell credentials,
proxy settings, custom certificate paths and loader overrides are not forwarded.
Downloads therefore require direct HTTPS access with system trust settings.

This limits environment inheritance. It does not sandbox filesystem access or
clean the environment of commands you start directly, such as Docker or Uvicorn.
Use a trusted checkout and avoid entering credentials into commands or logs.

## Dashboard dependency

Streamlit requires Pillow. The dashboard pins the [maintainers’ fix](https://github.com/python-pillow/Pillow/commit/f1d7ae17507a9131ee5f7599dd045a6ef4d40e08)
for [GHSA-rr9w-vmjp-9cg9](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9).
At the time of this change, the fixed 13.1.0 release was unavailable on PyPI.
The temporary build identifies itself as 13.1.0.dev0. The version string
by itself cannot establish whether the fix is present.

Pip checks the source archive SHA-256 before building. The launcher and CI
check the installed source URL, archive hash and import location. This checks
installation provenance, not the integrity of every file on the machine.
The build disables JPEG support because the dashboard uses charts and PNGs.
Use a dedicated project environment. Do not reuse this build for JPEG workflows.

When a fixed stable wheel is available, replace the temporary requirement,
update the provenance check and setup instructions, and rerun the dashboard
tests and dependency audit. The separate simulation API image does not install
the dashboard requirements.
