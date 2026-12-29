#!/usr/bin/env python3
"""Fingerprint the brief, task rounds, rubric and input materials.

    python identify.py                # human-readable block
    python identify.py --json         # JSON object
    python identify.py --write-sums   # also update input/SHA256SUMS

The combined `key` is SHA-256 over the sorted (path, file SHA-256) pairs of
the brief group and the input group. It is a revision fingerprint, not a
statement about what is semantically similar to another pack.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

BRIEF_GROUP = [
    "brief.md",
    "rubric.md",
    "task/round-1.md",
    "task/round-2.md",
    "task/round-3.md",
]

INPUT_EXCLUDE = {"input/SHA256SUMS"}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def input_files() -> list[Path]:
    files = []
    for path in sorted((ROOT / "input").rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(ROOT).as_posix()
        if rel in INPUT_EXCLUDE:
            continue
        if "__pycache__" in path.parts:
            continue
        files.append(path)
    return files


def brief_files() -> list[Path]:
    return [ROOT / rel for rel in BRIEF_GROUP]


def group_hashes(files: list[Path]) -> dict:
    result = {}
    for path in files:
        result[path.relative_to(ROOT).as_posix()] = sha256_file(path)
    return result


def combine(group: dict) -> str:
    digest = hashlib.sha256()
    for rel in sorted(group):
        digest.update(rel.encode("utf-8"))
        digest.update(b"\0")
        digest.update(group[rel].encode("ascii"))
        digest.update(b"\n")
    return digest.hexdigest()


def build_document() -> dict:
    brief = group_hashes(brief_files())
    inputs = group_hashes(input_files())
    brief_key = combine(brief)
    input_key = combine(inputs)
    key = hashlib.sha256((brief_key + ":" + input_key).encode("ascii")).hexdigest()
    return {
        "schema": 1,
        "briefFiles": brief,
        "inputFiles": inputs,
        "briefKey": brief_key,
        "inputKey": input_key,
        "key": key,
    }


def write_sums() -> int:
    lines = []
    for path in input_files():
        rel = path.relative_to(ROOT / "input").as_posix()
        lines.append(f"{sha256_file(path)}  {rel}")
    target = ROOT / "input" / "SHA256SUMS"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return len(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--write-sums", action="store_true")
    args = parser.parse_args()

    doc = build_document()
    if args.write_sums:
        count = write_sums()
        if not args.json:
            print(f"wrote input/SHA256SUMS ({count} files)")
    if args.json:
        print(json.dumps(doc, ensure_ascii=False, indent=2))
        return 0

    print("# brief files")
    for rel in sorted(doc["briefFiles"]):
        print(f"{doc['briefFiles'][rel]}  {rel}")
    print("# input files")
    for rel in sorted(doc["inputFiles"]):
        print(f"{doc['inputFiles'][rel]}  {rel}")
    print("# group and combined keys")
    print(f"briefKey  {doc['briefKey']}")
    print(f"inputKey  {doc['inputKey']}")
    print(f"key       {doc['key']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
