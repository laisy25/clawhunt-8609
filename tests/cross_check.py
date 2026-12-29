#!/usr/bin/env python3
"""Byte-identical-file comparison with other unpacked packs.

    python tests/cross_check.py DIR [DIR ...]
    python tests/cross_check.py DIR --out evidence/cross-check.txt

Only regular files are compared (SHA-256 of raw bytes). `.git`,
`__pycache__`, `.pytest_cache` and `node_modules` are ignored on both sides.
A zero count is evidence about this sample only; it is not a semantic
uniqueness proof for all possible generated tasks.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", "node_modules"}


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def collect(root: Path) -> dict[str, str]:
    result = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        result[path.relative_to(root).as_posix()] = digest(path)
    return result


def compare(mine: dict[str, str], target: Path) -> tuple[int, int, list[str]]:
    theirs = collect(target)
    common = sorted(set(mine) & set(theirs))
    identical = [rel for rel in common if mine[rel] == theirs[rel]]
    return len(mine), len(theirs), identical


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("targets", nargs="+")
    parser.add_argument("--out", help="also write this text file")
    args = parser.parse_args()

    mine = collect(ROOT)
    lines = [f"source: {ROOT.name}", f"source files: {len(mine)}"]
    total_identical = 0
    for raw in args.targets:
        target = Path(raw).expanduser().resolve()
        if not target.is_dir():
            lines.append(f"target: {target.name} — MISSING DIRECTORY")
            total_identical += 1
            continue
        own_count, their_count, identical = compare(mine, target)
        total_identical += len(identical)
        lines.append(
            f"target: {target.name} — target files: {their_count}; "
            f"common paths: {len(set(mine) & set(collect(target)))}; "
            f"byte-identical files: {len(identical)}"
        )
        for rel in identical:
            lines.append(f"  identical: {rel}")

    lines.append(f"TOTAL IDENTICAL FILES: {total_identical}")
    text = "\n".join(lines) + "\n"
    print(text, end="")
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8", newline="\n")
    return 0 if total_identical == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
