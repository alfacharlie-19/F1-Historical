"""Download an F1DB SQLite release and verify its checksum."""

from __future__ import annotations

import hashlib
import json
import os
import urllib.request
import zipfile
from pathlib import Path

REPO = "f1db/f1db"
ASSET = "f1db-sqlite.zip"
CHECKSUMS = "checksums_sha256.txt"
USER_AGENT = "f1-historical-pipeline"


def _get(url: str) -> bytes:
    headers = {"User-Agent": USER_AGENT}
    token = os.environ.get("GITHUB_TOKEN")
    if token and url.startswith("https://api.github.com/"):
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.read()


def latest_release_tag() -> str:
    data = json.loads(_get(f"https://api.github.com/repos/{REPO}/releases/latest"))
    return data["tag_name"]


def download(tag: str, raw_dir: Path) -> tuple[Path, str]:
    """Return (path to f1db.db, sha256 of the zip). Reuses a verified download."""
    dest = raw_dir / tag
    dest.mkdir(parents=True, exist_ok=True)
    zip_path = dest / ASSET
    db_path = dest / "f1db.db"
    base = f"https://github.com/{REPO}/releases/download/{tag}"

    checksums = _get(f"{base}/{CHECKSUMS}").decode()
    expected = next(
        line.split()[0] for line in checksums.splitlines() if line.strip().endswith(f" {ASSET}")
    )

    if not zip_path.exists() or _sha256(zip_path) != expected:
        zip_path.write_bytes(_get(f"{base}/{ASSET}"))
    actual = _sha256(zip_path)
    if actual != expected:
        raise RuntimeError(f"Checksum mismatch for {ASSET} {tag}: {actual} != {expected}")

    if not db_path.exists():
        with zipfile.ZipFile(zip_path) as zf:
            name = next(n for n in zf.namelist() if n.endswith(".db"))
            with zf.open(name) as src, open(db_path, "wb") as out:
                out.write(src.read())
    return db_path, actual


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()
