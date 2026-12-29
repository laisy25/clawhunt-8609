#!/usr/bin/env python3
"""Copy the pack to a fresh temporary directory and verify it there.

    python scripts/clean_run.py

Checks:
  1. input/generate.py is deterministic (no files under input/ or reference/ change)
  2. tests/oracle.py --check
  3. node tests/engine.test.js
  4. python -m pytest -q (Playwright E2E)

Needs Node.js 20+ and, for step 4, pytest + Playwright + Chromium. The copied
pack itself has no runtime dependencies. The temporary path is never printed.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP = {".git", "__pycache__", ".pytest_cache", "node_modules"}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def snapshot(root: Path) -> dict[str, str]:
    result = {}
    for folder in ("input", "reference"):
        for path in sorted((root / folder).rglob("*")):
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            result[path.relative_to(root).as_posix()] = sha256(path)
    return result


def run(args: list[str], cwd: Path, timeout: int = 600) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        env.pop(key, None)
    shown = ["python" if arg == sys.executable else arg for arg in args]
    print("$ " + " ".join(shown), flush=True)
    return subprocess.run(
        args,
        cwd=str(cwd),
        env=env,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        timeout=timeout,
    )


def fail(result: subprocess.CompletedProcess, label: str) -> None:
    print(f"{label}: FAILED", flush=True)
    if result.stdout:
        print(result.stdout[-4000:], flush=True)
    if result.stderr:
        print(result.stderr[-4000:], file=sys.stderr, flush=True)
    raise SystemExit(1)


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="shdc-clean-") as temp:
        target = Path(temp) / ROOT.name
        shutil.copytree(
            ROOT,
            target,
            ignore=shutil.ignore_patterns(*SKIP),
        )
        print(f"clean copy: {ROOT.name} ({len(list(target.rglob('*')))} entries)", flush=True)

        before = snapshot(target)
        result = run([sys.executable, "input/generate.py"], target)
        if result.returncode != 0:
            fail(result, "generate")
        after = snapshot(target)
        changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
        if changed:
            print("generate: non-deterministic files:", changed[:10], flush=True)
            return 1
        print(f"generate: deterministic ({len(before)} files unchanged)", flush=True)

        result = run([sys.executable, "tests/oracle.py", "--check"], target)
        if result.returncode != 0:
            fail(result, "oracle")
        print("oracle: PASS", flush=True)

        result = run(["node", "tests/engine.test.js"], target)
        if result.returncode != 0:
            fail(result, "engine")
        print("engine: " + result.stdout.strip().splitlines()[-1], flush=True)

        result = run([sys.executable, "-m", "pytest", "-q"], target)
        if result.returncode != 0:
            fail(result, "e2e")
        tail = result.stdout.strip().splitlines()[-1] if result.stdout.strip() else "passed"
        print("e2e: " + tail, flush=True)

    print("CLEAN RUN PASS", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
