"""Verify the temporary upstream security pin before launching Streamlit."""
import json
from importlib.metadata import distribution
from pathlib import Path

REVISION = "f1d7ae17507a9131ee5f7599dd045a6ef4d40e08"  # pragma: allowlist secret (public Pillow commit ID)
ARCHIVE_SHA256 = "df52016021bf423b62e56a09d5feb303d3ff429c320df4b2dbe7dff6bff25e05"  # pragma: allowlist secret (public source digest)
URL = f"https://github.com/python-pillow/Pillow/archive/{REVISION}.tar.gz"


def main():
    installed = distribution("Pillow")
    source = json.loads(installed.read_text("direct_url.json") or "{}")
    hashes = source.get("archive_info", {}).get("hashes", {})
    if (installed.version != "13.1.0.dev0" or source.get("url") != URL
            or hashes.get("sha256") != ARCHIVE_SHA256):
        raise SystemExit("Unverified Pillow build. Reinstall reports/requirements-v2.txt.")
    from PIL import Image, ImageMath

    if Path(Image.__file__).resolve() != Path(installed.locate_file("PIL/Image.py")).resolve():
        raise SystemExit("Pillow import does not match the verified distribution.")
    if not callable(ImageMath.lambda_eval):
        raise SystemExit("Pillow image math extension is unavailable.")
    print("Pillow source and archive hash verified", installed.version, REVISION[:12])


if __name__ == "__main__":
    main()
