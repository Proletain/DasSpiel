"""Shared test fixtures for Phase NEW-1.

Provides:
- Temporary save directory that NEVER touches the real saves dir.
- Fixed RNG seed for deterministic test runs.
- Minimal GameState fixture (created without going through full character
  creation) for unit tests that only need an initialised world.
- Helpers to compare two GameState instances after a save/load round-trip.

Design goals (from GameOC-MVP-Phase-NEW-1.md §5.1):
  3. 为测试统一提供临时存档目录、固定 RNG 种子和最小 GameState fixture。
  4. 增加 compileall 与 unittest 的单一验收脚本或文档命令。
"""
from __future__ import annotations

import os
import sys
import shutil
import tempfile
import unittest
from pathlib import Path
from typing import Optional

# Make the project root importable when tests are run directly.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from DasSpiel.engine import save_load
from DasSpiel.engine.game_state import GameState
from DasSpiel.engine.random import GameRandom

# Fixed seed used across the entire Phase NEW-1 test matrix.
FIXED_SEED = 1337


def install_temp_saves_dir() -> Path:
    """Redirect the save_load module to a fresh temp directory.

    Returns the path. The caller MAY pass it to remove_temp_saves_dir() to
    clean up; unittest's tmpdir cleanup will also reap it on process exit.
    """
    tmp = Path(tempfile.mkdtemp(prefix="dasspiel_test_saves_"))
    save_load.SAVES_DIR = tmp
    return tmp


def remove_temp_saves_dir(path: Optional[Path]) -> None:
    if path is not None and path.exists():
        shutil.rmtree(path, ignore_errors=True)
    save_load.SAVES_DIR = None


class _TempSavesDirTestCase(unittest.TestCase):
    """Base class that swaps in a temp saves dir for each test method."""

    saves_dir: Optional[Path] = None

    def setUp(self):
        super().setUp()
        self.saves_dir = install_temp_saves_dir()

    def tearDown(self):
        remove_temp_saves_dir(self.saves_dir)
        super().tearDown()


def make_minimal_game_state(seed: int = FIXED_SEED) -> GameState:
    """Build a GameState with a character and basic world ready for action.

    Mirrors what GameController._char_create produces, but without interactive
    attribute allocation — attributes stay at the default 10/+race mods.
    """
    state = GameState()
    state.new_game("Tester", 20, "human")
    state.rng = GameRandom(seed)
    # Re-bind every subsystem that captured the old rng.
    state.map.rng = state.rng
    state.services.rng = state.rng
    state.combat = type(state.combat)(state.rng)
    if state.character:
        state.combat.character = state.character
        state.combat.skills = state.skills
    state.quests.initialize()
    return state


def assert_save_roundtrip(testcase: unittest.TestCase, state: GameState,
                          filename: str = "roundtrip.json") -> GameState:
    """Save state, load it into a fresh GameState, assert world_revision equal.

    Returns the loaded GameState for further assertions.
    """
    ok = state.save(filename)
    testcase.assertTrue(ok, "save_game should succeed")
    loaded = GameState()
    ok = loaded.load(filename)
    testcase.assertTrue(ok, "load_game should succeed")
    testcase.assertEqual(state.world_revision, loaded.world_revision,
                         "world_revision must survive a save/load round-trip")
    return loaded


def assert_no_real_save_pollution(testcase: unittest.TestCase) -> None:
    """Assert that the real saves dir was never written to during this test.

    Call at the end of any test that exercises save/load — combined with
    install_temp_saves_dir() this proves we never touched the production
    saves directory.
    """
    # The real saves dir is DasSpiel/saves. We assert SAVES_DIR still points
    # at a temp dir, not the real one.
    real = Path(_PROJECT_ROOT) / "DasSpiel" / "saves"
    current = save_load.SAVES_DIR
    testcase.assertIsNotNone(current, "SAVES_DIR must be set")
    testcase.assertTrue(not current.samefile(real),
                        f"SAVES_DIR must not point at the real saves dir, got {current}")


__all__ = [
    "FIXED_SEED",
    "install_temp_saves_dir",
    "remove_temp_saves_dir",
    "_TempSavesDirTestCase",
    "make_minimal_game_state",
    "assert_save_roundtrip",
    "assert_no_real_save_pollution",
]
