"""Narration cache — caches AI outputs by event+context hash."""
from __future__ import annotations
import hashlib
import json
from .validator import NarrationResult


class NarrationCache:
    """Caches verified narration text to avoid redundant AI calls."""

    def __init__(self):
        self._cache: dict[str, dict] = {}

    def _make_key(self, event_id: str, request_type: str,
                  prompt_version: str, context_hash: str = "") -> str:
        raw = f"{event_id}|{request_type}|{prompt_version}|{context_hash}"
        return hashlib.sha256(raw.encode()).hexdigest()[:16]

    def get(self, event_id: str, request_type: str,
            prompt_version: str, context: dict = None) -> NarrationResult | None:
        ctx_hash = self._context_hash(context) if context else ""
        key = self._make_key(event_id, request_type, prompt_version, ctx_hash)
        entry = self._cache.get(key)
        if not entry:
            return None
        return NarrationResult(
            text=entry["text"], source="cache",
            event_id=event_id, prompt_version=prompt_version,
            safe=True,
        )

    def set(self, event_id: str, request_type: str,
            prompt_version: str, text: str, context: dict = None):
        ctx_hash = self._context_hash(context) if context else ""
        key = self._make_key(event_id, request_type, prompt_version, ctx_hash)
        self._cache[key] = {"text": text, "source": "ai"}

    def _context_hash(self, context: dict) -> str:
        sorted_str = json.dumps(context, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(sorted_str.encode()).hexdigest()[:8]

    def to_dict(self) -> dict:
        return {"entries": dict(self._cache)}

    @classmethod
    def from_dict(cls, d: dict) -> "NarrationCache":
        nc = cls()
        nc._cache = d.get("entries", {})
        return nc
