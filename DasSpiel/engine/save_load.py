"""Save/load game state."""
from __future__ import annotations
import json
import os
import shutil
from pathlib import Path


SAVES_DIR = None


def get_saves_dir() -> Path:
    global SAVES_DIR
    if SAVES_DIR is None:
        # Use saves directory next to the DasSpiel package
        base = Path(__file__).resolve().parent.parent
        SAVES_DIR = base / "saves"
        SAVES_DIR.mkdir(exist_ok=True)
    return SAVES_DIR


def save_game(state_dict: dict, filename: str = "autosave.json") -> bool:
    """Save game to file with atomic replace."""
    saves_dir = get_saves_dir()
    path = saves_dir / filename
    tmp_path = saves_dir / f"{filename}.tmp"
    bak_path = saves_dir / f"{filename}.bak"

    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(state_dict, f, ensure_ascii=False, indent=2)

        # Backup existing save
        if path.exists():
            try:
                shutil.copy2(path, bak_path)
            except:
                pass

        # Atomic replace
        tmp_path.replace(path)
        return True
    except Exception as e:
        print(f"存档失败：{e}")
        return False


def load_game(filename: str = "autosave.json") -> dict | None:
    """Load game from file, migrating schema if needed."""
    saves_dir = get_saves_dir()
    path = saves_dir / filename
    if not path.exists():
        return None

    try:
        with open(path, "r", encoding="utf-8") as f:
            state = json.load(f)

        # Batch 9: schema migration — run before returning.
        from ..data.schema_version import migrate
        state = migrate(state)

        return state
    except Exception as e:
        print(f"读取存档失败：{e}")
        # Try backup if main file is corrupted.
        bak_path = saves_dir / f"{filename}.bak"
        if bak_path.exists():
            try:
                with open(bak_path, "r", encoding="utf-8") as f:
                    state = json.load(f)
                state = migrate(state)
                print(f"已从备份文件恢复：{filename}.bak")
                return state
            except Exception as be:
                print(f"备份文件也无法读取：{be}")
        return None


def list_saves() -> list[str]:
    """List save files."""
    saves_dir = get_saves_dir()
    saves = []
    for f in saves_dir.glob("*.json"):
        if f.suffix == ".json" and not f.name.endswith(".tmp") and not f.name.endswith(".bak"):
            saves.append(f.name)
    return saves


def delete_save(filename: str) -> bool:
    saves_dir = get_saves_dir()
    path = saves_dir / filename
    if path.exists():
        path.unlink()
        return True
    return False
