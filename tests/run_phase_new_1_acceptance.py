"""Phase NEW-1 acceptance runner.

Single entry-point for the two mandatory verification commands required by
GameOC-MVP-Phase-NEW-1.md §5.2:

    python -m compileall -q DasSpiel tests
    python -m unittest discover -s tests -v

Usage:
    python -m DasSpiel.tools.run_phase_new_1_tests
    python tests/run_phase_new_1_acceptance.py

Exit code is 0 only when:
  * compileall succeeds
  * unittest discovers and runs everything under tests/ and all pass
  * the production saves directory's file list + mtimes are unchanged
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DAS_SPIEL_PKG = PROJECT_ROOT / "DasSpiel"
TESTS_DIR = PROJECT_ROOT / "tests"
PROD_SAVES_DIR = DAS_SPIEL_PKG / "saves"


def _snapshot_dir(path: Path) -> dict[str, tuple[float, int]]:
    """Map filename -> (mtime, size) for every file in `path`."""
    snap: dict[str, tuple[float, int]] = {}
    if not path.exists():
        return snap
    for entry in path.rglob("*"):
        if entry.is_file():
            stat = entry.stat()
            rel = str(entry.relative_to(path))
            snap[rel] = (stat.st_mtime, stat.st_size)
    return snap


def run_compileall() -> int:
    print("[acceptance] running: python -m compileall -q DasSpiel tests")
    rc = subprocess.call(
        [sys.executable, "-m", "compileall", "-q",
         str(DAS_SPIEL_PKG), str(TESTS_DIR)],
        cwd=str(PROJECT_ROOT),
    )
    print(f"[acceptance] compileall exit code = {rc}")
    return rc


def run_unittest() -> int:
    print("[acceptance] running: python -m unittest discover -s tests")
    # Ensure project root is importable so that ``DasSpiel`` can be resolved.
    root_str = str(PROJECT_ROOT)
    if root_str not in sys.path:
        sys.path.insert(0, root_str)
    loader = unittest.defaultTestLoader
    suite = loader.discover(start_dir=str(TESTS_DIR))
    runner = unittest.TextTestRunner(verbosity=1)
    result = runner.run(suite)
    return 0 if result.wasSuccessful() else 1


def check_prod_saves_unchanged(before: dict[str, tuple[float, int]]) -> bool:
    after = _snapshot_dir(PROD_SAVES_DIR)
    if before.keys() != after.keys():
        print(f"[acceptance] FAIL: production saves dir file set changed")
        print(f"  before: {sorted(before.keys())}")
        print(f"  after:  {sorted(after.keys())}")
        return False
    for name, (mt, sz) in before.items():
        if after[name] != (mt, sz):
            print(f"[acceptance] FAIL: production saves file '{name}' was modified")
            print(f"  before mtime={mt} size={sz}")
            print(f"  after  mtime={after[name][0]} size={after[name][1]}")
            return False
    print("[acceptance] production saves dir untouched")
    return True


def main() -> int:
    before = _snapshot_dir(PROD_SAVES_DIR)
    rc_compile = run_compileall()
    if rc_compile != 0:
        return rc_compile
    rc_unittest = run_unittest()
    if rc_unittest != 0:
        return rc_unittest
    if not check_prod_saves_unchanged(before):
        return 2
    print("[acceptance] ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
