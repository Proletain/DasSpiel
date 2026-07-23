"""NarrationResult — unified output from all narrators."""
from __future__ import annotations
from dataclasses import dataclass, field


@dataclass
class NarrationResult:
    text: str
    source: str = "template"  # "template" | "ai" | "cache"
    event_id: str = ""
    prompt_version: str = ""
    safe: bool = True
    fallback_reason: str = ""
