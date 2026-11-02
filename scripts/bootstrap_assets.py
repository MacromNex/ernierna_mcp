#!/usr/bin/env python3
"""Bootstrap the pinned upstream repository and checked model assets."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MANIFEST = PROJECT_ROOT / "configs" / "model_assets.json"


def load_manifest(path):
    manifest = json.loads(Path(path).read_text())
    if manifest.get("schema_version") != 1:
        raise ValueError(f"Unsupported asset manifest schema: {manifest.get('schema_version')}")
    return manifest


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def bootstrap_upstream(args, manifest):
    repository = (
        args.repository
        or os.environ.get("ERNIERNA_UPSTREAM_REPOSITORY")
        or manifest["upstream"]["repository"]
    )
    commit = (
        args.commit
        or os.environ.get("ERNIERNA_UPSTREAM_COMMIT")
        or manifest["upstream"]["commit"]
    )
    destination = Path(args.destination or PROJECT_ROOT / "repo" / "ERNIE-RNA").expanduser().resolve()

    if destination.exists() and (destination / "environment.yml").is_file():
        print(f"Upstream already available: {destination}")
        return
    if destination.exists() and any(destination.iterdir()):
        raise RuntimeError(f"Upstream destination exists but is not a usable checkout: {destination}")

    destination.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["git", "clone", "--no-checkout", repository, str(destination)],
        check=True,
    )
    subprocess.run(["git", "-C", str(destination), "checkout", "--detach", commit], check=True)
    if not (destination / "environment.yml").is_file():
        raise RuntimeError("Pinned upstream checkout is missing environment.yml")
    print(f"Upstream ready: {destination} @ {commit}")


def checkpoint_url(source):
    if source.get("type") == "google_drive" and source.get("file_id"):
        return (
            "https://drive.usercontent.google.com/download"
            f"?id={source['file_id']}&export=download&confirm=t"
        )
    url = source.get("url")
    if not url:
        raise ValueError(f"Checkpoint source has no URL: {source}")
    return url


def download(url, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(target.suffix + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": "ernierna-mcp-assets/1"})
    last_error = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=120) as response, open(temporary, "wb") as output:
                shutil.copyfileobj(response, output, length=1024 * 1024)
            temporary.replace(target)
            return
        except Exception as error:
            last_error = error
            if temporary.exists():
                temporary.unlink()
            if attempt < 2:
                time.sleep(2 ** attempt)
    raise RuntimeError(f"Download failed after 3 attempts: {url}: {last_error}")


def install_checkpoint(entry, root, source_dir):
    destination = root / entry["destination"]
    expected = entry["sha256"].lower()
    if destination.is_file() and sha256(destination) == expected:
        print(f"Already verified: {destination}")
        return

    if source_dir:
        source = source_dir / entry["name"]
        if not source.is_file():
            raise FileNotFoundError(f"Missing local checkpoint source: {source}")
        temporary = destination.with_suffix(destination.suffix + ".part")
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, temporary)
    else:
        temporary = destination.with_suffix(destination.suffix + ".download")
        download(checkpoint_url(entry["source"]), temporary)

    try:
        actual = sha256(temporary)
        if actual != expected:
            raise RuntimeError(
                f"Checksum mismatch for {entry['name']}: expected {expected}, got {actual}"
            )
        temporary.replace(destination)
    finally:
        if temporary.exists():
            temporary.unlink()
    print(f"Installed: {destination}")


def bootstrap_checkpoints(args, manifest):
    root = Path(args.root or PROJECT_ROOT).expanduser().resolve()
    source_dir = Path(args.source_dir).expanduser().resolve() if args.source_dir else None
    entries = manifest["files"]
    if args.core:
        entries = [entry for entry in entries if entry.get("core")]
    if args.names:
        selected = set(args.names)
        entries = [entry for entry in entries if entry["name"] in selected]
        missing = selected - {entry["name"] for entry in entries}
        if missing:
            raise ValueError(f"Unknown checkpoint names: {sorted(missing)}")

    for entry in entries:
        install_checkpoint(entry, root, source_dir)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    upstream = subparsers.add_parser("upstream")
    upstream.add_argument("--repository")
    upstream.add_argument("--commit")
    upstream.add_argument("--destination")

    checkpoints = subparsers.add_parser("checkpoints")
    checkpoints.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    checkpoints.add_argument("--source-dir")
    checkpoints.add_argument("--root")
    selection = checkpoints.add_mutually_exclusive_group()
    selection.add_argument("--core", action="store_true")
    selection.add_argument("--all", action="store_true")
    checkpoints.add_argument("--names", nargs="+")

    args = parser.parse_args()
    manifest = load_manifest(getattr(args, "manifest", DEFAULT_MANIFEST))
    if args.command == "upstream":
        bootstrap_upstream(args, manifest)
    else:
        bootstrap_checkpoints(args, manifest)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"bootstrap_assets: {error}", file=sys.stderr)
        raise SystemExit(1)
