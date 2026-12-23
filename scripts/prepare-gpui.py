#!/usr/bin/env python3

import hashlib
import json
import re
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path


def git(directory: Path, *arguments: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(directory), *arguments])


def prepare(repository: Path) -> None:
    manifest = tomllib.loads((repository / "Cargo.toml").read_text(encoding="utf-8"))
    dependencies = manifest["workspace"]["dependencies"]
    source = dependencies["gpui"]["git"]
    revision = dependencies["gpui"]["rev"]
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("gpui.rev must be a full commit SHA in Cargo.toml")
    if any(
        dependencies["gpui_platform"][key] != dependencies["gpui"][key]
        for key in ("git", "rev")
    ):
        raise ValueError("gpui and gpui_platform must use the same source and revision")

    patches = sorted((repository / "patches" / "gpui").glob("*.patch"))
    if not patches:
        raise ValueError("No GPUI patches found")
    specification = {
        "source": source,
        "revision": revision,
        "patches": {
            patch.name: hashlib.sha256(patch.read_bytes()).hexdigest()
            for patch in patches
        },
    }
    destination = repository / "vendor" / "gpui"
    stamp_relative = Path(".git") / "soukou-patches.json"
    if destination.exists():
        stamp = destination / stamp_relative
        if stamp.is_file():
            previous = json.loads(stamp.read_text(encoding="utf-8"))
            current_diff = git(destination, "diff", "--binary", "HEAD")
            if (
                previous.get("specification") == specification
                and git(destination, "rev-parse", "HEAD").decode().strip() == revision
                and previous.get("diff") == hashlib.sha256(current_diff).hexdigest()
                and not git(destination, "ls-files", "--others", "--exclude-standard")
            ):
                print(f"GPUI {revision[:12]} is ready.")
                return
        raise ValueError(
            "vendor/gpui differs from the prepared source or the requested patches. "
            "Move it aside to preserve any local changes, then run this script again."
        )

    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="gpui-", dir=destination.parent) as temporary:
        checkout = Path(temporary) / "checkout"
        checkout.mkdir()
        git(checkout, "init", "--quiet")
        git(checkout, "config", "core.autocrlf", "false")
        git(checkout, "remote", "add", "origin", source)
        git(checkout, "fetch", "--depth=1", "origin", revision)
        git(checkout, "checkout", "--quiet", "--detach", "FETCH_HEAD")
        if git(checkout, "rev-parse", "HEAD").decode().strip() != revision:
            raise ValueError("Fetched GPUI revision does not match Cargo.toml")
        for patch in patches:
            git(checkout, "apply", "--check", str(patch))
            git(checkout, "apply", str(patch))
        stamp = {
            "specification": specification,
            "diff": hashlib.sha256(git(checkout, "diff", "--binary", "HEAD")).hexdigest(),
        }
        (checkout / stamp_relative).write_text(json.dumps(stamp, indent=2), encoding="utf-8")
        checkout.rename(destination)
    print(f"Prepared GPUI {revision[:12]} with {len(patches)} patches.")


if __name__ == "__main__":
    try:
        prepare(Path(__file__).resolve().parent.parent)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        print(f"Could not prepare GPUI: {error}", file=sys.stderr)
        sys.exit(1)
