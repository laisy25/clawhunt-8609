#!/usr/bin/env python3
"""Write or check MANIFEST.sha256 for every delivered file.

    python scripts/file_manifest.py          # write MANIFEST.sha256
    python scripts/file_manifest.py --check  # verify it against the tree

The manifest itself is excluded, as are VCS internals and tool caches:
`.git`, `__pycache__`, `.pytest_cache`, `node_modules`. Paths are relative,
POSIX-style, sorted. Standard `sha256sum` format: "<hex>  <path>".
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "MANIFEST.sha256"
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", "node_modules"}


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def deliverables() -> list[Path]:
    out = []
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file() or path == MANIFEST:
            continue
        if any(part in SKIP_DIRS for part in path.relative_to(ROOT).parts):
            continue
        out.append(path)
    return out


def build_text() -> tuple[str, int]:
    lines = []
    files = deliverables()
    for path in files:
        rel = path.relative_to(ROOT).as_posix()
        lines.append(f"{digest(path)}  {rel}")
    return "\n".join(lines) + "\n", len(files)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    text, count = build_text()
    if args.check:
        if not MANIFEST.exists():
            print("MANIFEST.sha256 is missing; run python scripts/file_manifest.py")
            return 1
        existing = MANIFEST.read_text(encoding="utf-8")
        if existing != text:
            print("MANIFEST.sha256 is stale; run python scripts/file_manifest.py")
            return 1
        print(f"MANIFEST.sha256 matches the tree ({count} files)")
        return 0
    MANIFEST.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote MANIFEST.sha256 ({count} files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
