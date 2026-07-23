"""Companion structured memory — long-term memory records and trackers.

Design principles from SillyTavern CharMemory / MemoryBooks:
- Clip (CompanionMemoryRecord): one-time event, fact, or promise
- Tracker (CompanionTracker): ongoing relationship status, open threads
- Separation: volatile state stays in GameState, memory is for conversation continuity
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class CompanionMemoryRecord:
    """A single structured memory entry for a companion."""
    memory_id: str
    companion_id: str
    memory_type: str          # shared_event | player_preference | promise | relationship_moment
                              # revealed_fact | open_thread | resolved_thread
    subject_ids: list[str] = field(default_factory=list)
    summary: str = ""
    keywords: list[str] = field(default_factory=list)
    source_turn_ids: list[str] = field(default_factory=list)
    source_event_ids: list[str] = field(default_factory=list)
    location_id: Optional[str] = None
    game_day: Optional[int] = None
    importance: int = 1       # 1..5
    confidence: str = "confirmed"  # confirmed | player_claim | inferred
    visibility: str = "companion_private"  # companion_private | shared
    status: str = "active"    # active | resolved | superseded
    supersedes_memory_id: Optional[str] = None
    created_at_revision: int = 0
    last_recalled_revision: Optional[int] = None

    def to_dict(self) -> dict:
        return {
            "memory_id": self.memory_id,
            "companion_id": self.companion_id,
            "memory_type": self.memory_type,
            "subject_ids": self.subject_ids,
            "summary": self.summary,
            "keywords": self.keywords,
            "source_turn_ids": self.source_turn_ids,
            "source_event_ids": self.source_event_ids,
            "location_id": self.location_id,
            "game_day": self.game_day,
            "importance": self.importance,
            "confidence": self.confidence,
            "visibility": self.visibility,
            "status": self.status,
            "supersedes_memory_id": self.supersedes_memory_id,
            "created_at_revision": self.created_at_revision,
            "last_recalled_revision": self.last_recalled_revision,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "CompanionMemoryRecord":
        return cls(
            memory_id=d.get("memory_id", ""),
            companion_id=d.get("companion_id", ""),
            memory_type=d.get("memory_type", ""),
            subject_ids=list(d.get("subject_ids", [])),
            summary=d.get("summary", ""),
            keywords=list(d.get("keywords", [])),
            source_turn_ids=list(d.get("source_turn_ids", [])),
            source_event_ids=list(d.get("source_event_ids", [])),
            location_id=d.get("location_id"),
            game_day=d.get("game_day"),
            importance=d.get("importance", 1),
            confidence=d.get("confidence", "confirmed"),
            visibility=d.get("visibility", "companion_private"),
            status=d.get("status", "active"),
            supersedes_memory_id=d.get("supersedes_memory_id"),
            created_at_revision=d.get("created_at_revision", 0),
            last_recalled_revision=d.get("last_recalled_revision"),
        )


@dataclass
class CompanionTracker:
    """Ongoing tracker: relationship direction, open promises, unresolved threads."""
    tracker_id: str
    companion_id: str
    tracker_type: str         # relationship | promise | open_thread
    current_summary: str
    supporting_memory_ids: list[str] = field(default_factory=list)
    status: str = "active"    # active | resolved
    updated_at_revision: int = 0

    def to_dict(self) -> dict:
        return {
            "tracker_id": self.tracker_id,
            "companion_id": self.companion_id,
            "tracker_type": self.tracker_type,
            "current_summary": self.current_summary,
            "supporting_memory_ids": self.supporting_memory_ids,
            "status": self.status,
            "updated_at_revision": self.updated_at_revision,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "CompanionTracker":
        return cls(
            tracker_id=d.get("tracker_id", ""),
            companion_id=d.get("companion_id", ""),
            tracker_type=d.get("tracker_type", ""),
            current_summary=d.get("current_summary", ""),
            supporting_memory_ids=list(d.get("supporting_memory_ids", [])),
            status=d.get("status", "active"),
            updated_at_revision=d.get("updated_at_revision", 0),
        )


@dataclass
class ConversationSummary:
    """Rolling summary of companion conversation outside recent window."""
    conversation_id: str
    companion_id: str
    covered_until_turn_id: str
    summary: str
    open_questions: list[str] = field(default_factory=list)
    referenced_memory_ids: list[str] = field(default_factory=list)
    version: int = 1

    def to_dict(self) -> dict:
        return {
            "conversation_id": self.conversation_id,
            "companion_id": self.companion_id,
            "covered_until_turn_id": self.covered_until_turn_id,
            "summary": self.summary,
            "open_questions": self.open_questions,
            "referenced_memory_ids": self.referenced_memory_ids,
            "version": self.version,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "ConversationSummary":
        return cls(
            conversation_id=d.get("conversation_id", ""),
            companion_id=d.get("companion_id", ""),
            covered_until_turn_id=d.get("covered_until_turn_id", ""),
            summary=d.get("summary", ""),
            open_questions=list(d.get("open_questions", [])),
            referenced_memory_ids=list(d.get("referenced_memory_ids", [])),
            version=d.get("version", 1),
        )


@dataclass
class MemoryCandidate:
    """A candidate memory proposed by AI, not yet committed."""
    memory_type: str
    summary: str
    keywords: list[str] = field(default_factory=list)
    source_turn_ids: list[str] = field(default_factory=list)
    proposed_importance: int = 1
    confidence: str = "confirmed"
    source_event_ids: list[str] = field(default_factory=list)
    subject_ids: list[str] = field(default_factory=list)
    location_id: Optional[str] = None


MEMORY_SCHEMA_VERSION = 1


@dataclass
class DialogueTurn:
    turn_id: str
    conversation_id: str
    role: str
    text: str

    def to_dict(self) -> dict:
        return {
            "turn_id": self.turn_id,
            "conversation_id": self.conversation_id,
            "role": self.role,
            "text": self.text,
        }
