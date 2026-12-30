#!/usr/bin/env python3
"""Fetch zig and cargo-zigbuild from PyPI for cross-compiling Rust to Arm64. No pip, no root.

    zig_tools.py DIR        prints the folder to put in front of PATH

They link against an old glibc (2.31), so the binaries start on boards with an older Linux as well.
Every file is checked against the SHA-256 that PyPI publishes.
"""
import hashlib
import io
import json
import os
import platform
import sys
import urllib.request
import zipfile
from pathlib import Path

PACKAGES = {"ziglang": "0.13.0", "cargo-zigbuild": "0.24.1"}


def fetch(url):
    with urllib.request.urlopen(url, timeout=120) as r:
        return r.read()


def main(argv):
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    root = Path(argv[0]).resolve()
    bin_dir = root / "bin"
    if not (bin_dir / "cargo-zigbuild").exists():
        for name, version in PACKAGES.items():
            files = json.loads(fetch(f"https://pypi.org/pypi/{name}/{version}/json"))["urls"]
            wheel = next(f for f in files if f["filename"].endswith(".whl") and "linux" in f["filename"]
                         and platform.machine() in f["filename"])
            data = fetch(wheel["url"])
            if hashlib.sha256(data).hexdigest() != wheel["digests"]["sha256"]:
                raise SystemExit(f"checksum of {wheel['filename']} is wrong")
            zipfile.ZipFile(io.BytesIO(data)).extractall(root)
        bin_dir.mkdir(exist_ok=True)
        zig = root / "ziglang" / "zig"
        zig.chmod(0o755)
        (bin_dir / "zig").unlink(missing_ok=True)
        (bin_dir / "zig").symlink_to(zig)
        tool = next(root.glob("cargo_zigbuild-*.data/scripts/cargo-zigbuild"))
        tool.chmod(0o755)
        os.replace(tool, bin_dir / "cargo-zigbuild")
    print(bin_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
