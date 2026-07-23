"""Companion memory store: proposal, validation, retrieval, dedup, commit.

Token budget and assembly covered in CONTEXT_BUDGET.
"""
from __future__ import annotations
import hashlib
import json
import re
from typing import Optional
from ..data.companion_memory import (
    CompanionMemoryRecord, CompanionTracker, ConversationSummary,
    MemoryCandidate, MEMORY_SCHEMA_VERSION,
)


ALLOWED_MEMORY_TYPES = {
    "shared_event", "player_preference", "promise", "relationship_moment",
    "revealed_fact", "open_thread", "resolved_thread",
}

ALLOWED_CONFIDENCE = {"confirmed", "player_claim", "inferred"}

# Companion prompt token budget (D06-22)
COMPANION_CONTEXT_BUDGET = {
    "max_input_tokens": 1200,
    "fixed_profile_tokens": 300,       # ~25%
    "state_snapshot_tokens": 180,      # ~15%
    "summary_tokens": 180,             # ~15%
    "retrieved_memory_tokens": 240,    # ~20%
    "recent_turn_tokens": 300,         # ~25%
    "output_reserve_tokens": 300,
    "max_retrieved_memories": 6,
    "max_recent_turns": 8,
    "max_summary_chars": 500,
}


class MemoryStore:
    """Deterministic memory store with candidate validation and dedup."""

    def __init__(self):
        self.records: dict[str, CompanionMemoryRecord] = {}
        self.trackers: dict[str, CompanionTracker] = {}
        self._processed_turn_ids: set[str] = set()

    def propose(self, candidates: list[MemoryCandidate],
                companion_id: str, world_revision: int,
                valid_turn_ids: set[str] | None = None,
                valid_event_ids: set[str] | None = None) -> list[CompanionMemoryRecord]:
        """Atomically validate and commit a candidate batch."""
        validated = []
        staged_keys = set()
        for candidate in candidates:
            item = self._validate_candidate(
                candidate, companion_id, valid_turn_ids, valid_event_ids)
            if item is None:
                return []
            dedup_key = item[1]
            if dedup_key in staged_keys:
                return []
            staged_keys.add(dedup_key)
            validated.append(item)

        committed = []
        for candidate, dedup_key in validated:
            rec = self._commit(candidate, companion_id, world_revision, dedup_key)
            committed.append(rec)
        return committed

    def _validate_candidate(self, candidate: MemoryCandidate, companion_id: str,
                            valid_turn_ids: set[str] | None,
                            valid_event_ids: set[str] | None):
        # Type check
        if candidate.memory_type not in ALLOWED_MEMORY_TYPES:
            return None
        # Confidence check
        if candidate.confidence not in ALLOWED_CONFIDENCE:
            return None
        # inferred → discard (no auto-learning in MVP)
        if candidate.confidence == "inferred":
            return None
        # Player claims stay as player_claim
        if candidate.memory_type == "player_preference" and candidate.confidence != "player_claim":
            return None
        if not candidate.source_turn_ids:
            return None
        if valid_turn_ids is not None and not set(candidate.source_turn_ids).issubset(valid_turn_ids):
            return None
        # Confirmed world/reveal facts require a real GameEvent/unlock source.
        if candidate.memory_type in ("shared_event", "revealed_fact"):
            if not candidate.source_event_ids:
                return None
            if valid_event_ids is not None and not set(candidate.source_event_ids).issubset(valid_event_ids):
                return None

        # Dedup check
        dedup_key = self._dedup_key(companion_id, candidate.memory_type,
                                     candidate.summary, candidate.source_turn_ids)
        for rec in self.records.values():
            if rec.companion_id == companion_id and rec.status == "active":
                existing_key = self._dedup_key(rec.companion_id, rec.memory_type,
                                               rec.summary, rec.source_turn_ids)
                if existing_key == dedup_key:
                    return None

        # Content length check
        if len(candidate.summary) > 200 or not candidate.summary.strip():
            return None

        return candidate, dedup_key

    def _commit(self, candidate: MemoryCandidate, companion_id: str,
                world_revision: int, dedup_key: str) -> CompanionMemoryRecord:

        # Mark source turns as processed
        for tid in candidate.source_turn_ids:
            self._processed_turn_ids.add(tid)

        # Commit
        mem_id = self._gen_memory_id(companion_id, dedup_key)
        rec = CompanionMemoryRecord(
            memory_id=mem_id,
            companion_id=companion_id,
            memory_type=candidate.memory_type,
            summary=candidate.summary,
            keywords=candidate.keywords,
            source_turn_ids=list(candidate.source_turn_ids),
            source_event_ids=list(candidate.source_event_ids),
            subject_ids=list(candidate.subject_ids),
            location_id=candidate.location_id,
            importance=min(5, max(1, candidate.proposed_importance)),
            confidence=candidate.confidence,
            status="active",
            created_at_revision=world_revision,
        )
        self.records[mem_id] = rec
        return rec

    def _dedup_key(self, companion_id: str, mem_type: str,
                   summary: str, source_ids: list[str]) -> str:
        """Stable dedup key for idempotent commit."""
        payload = f"{companion_id}:{mem_type}:{summary}:{sorted(source_ids)}"
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]

    def _gen_memory_id(self, companion_id: str, dedup_key: str) -> str:
        return f"mem_{companion_id}_{dedup_key[:8]}"

    def query(self, companion_id: str, utterance: str,
              location_id: str = "", max_results: int = 6) -> list[CompanionMemoryRecord]:
        """Retrieve relevant active memories for current conversation turn."""
        keywords = self._extract_keywords(utterance)
        scored: list[tuple[float, CompanionMemoryRecord]] = []

        for rec in self.records.values():
            if rec.companion_id != companion_id:
                continue
            if rec.status != "active":
                continue

            score = 0.0
            base_match = False
            # Keyword match
            if keywords and rec.keywords:
                kw_match = len(set(keywords) & set(rec.keywords)) / max(1, len(keywords))
                if kw_match > 0:
                    base_match = True
                    score += 4.0 * kw_match
            # Location match
            if location_id and rec.location_id == location_id:
                base_match = True
                score += 3.0
            # Importance bonus only if base_match
            if base_match:
                score += rec.importance
            # Recency penalty
            if base_match and rec.last_recalled_revision:
                score -= 0.5

            if score > 0:
                scored.append((score, rec))

        # Sort by score desc, take top N
        scored.sort(key=lambda x: x[0], reverse=True)
        results = []
        for _, rec in scored[:max_results]:
            results.append(rec)
        return results

    def _extract_keywords(self, text: str) -> list[str]:
        """Simple keyword extraction (to be replaced by embedding in future)."""
        import re
        # Extract 2-char CJK bigrams + alphabetic tokens
        cjk = re.findall(r'[\u4e00-\u9fff]', text.lower())
        tokens = []
        for i in range(len(cjk) - 1):
            tokens.append(cjk[i] + cjk[i+1])
        alpha = re.findall(r'[a-zA-Z]{2,}', text.lower())
        tokens.extend(alpha)
        # Also include single chars for partial match
        tokens.extend(cjk)
        return list(set(tokens))

    def supersede(self, memory_id: str, world_revision: int) -> bool:
        """Mark a memory as superseded."""
        if memory_id in self.records:
            self.records[memory_id].status = "superseded"
            self.records[memory_id].last_recalled_revision = world_revision
            return True
        return False

    def to_dict(self) -> dict:
        return {
            "memory_schema_version": MEMORY_SCHEMA_VERSION,
            "records": {k: v.to_dict() for k, v in self.records.items()},
            "trackers": {k: v.to_dict() for k, v in self.trackers.items()},
            "processed_turn_ids": list(self._processed_turn_ids),
        }

    @classmethod
    def from_dict(cls, d: dict) -> "MemoryStore":
        version = d.get("memory_schema_version", 0)
        if version != MEMORY_SCHEMA_VERSION:
            # Unknown schema → isolate, don't guess
            return cls()
        store = cls()
        store.records = {k: CompanionMemoryRecord.from_dict(v)
                         for k, v in d.get("records", {}).items()}
        store.trackers = {k: CompanionTracker.from_dict(v)
                          for k, v in d.get("trackers", {}).items()}
        store._processed_turn_ids = set(d.get("processed_turn_ids", []))
        return store

    def get_memory_by_id(self, memory_id: str) -> Optional[CompanionMemoryRecord]:
        return self.records.get(memory_id)


def assemble_companion_prompt(
    state, player_utterance: str,
    recent_turns: list[dict],
    summary: Optional[ConversationSummary] = None,
    memory_store: Optional[MemoryStore] = None,
) -> dict:
    """D06-22: assemble companion prompt within token budget.

    Returns a dict with sections: system_rules, state_snapshot, summary, memories, recent_turns, utterance.
    """
    budget = COMPANION_CONTEXT_BUDGET
    companion = state.companion

    # System rules (immutable)
    system_rules = (
        "你是莉莉，玩家当前的搭档。你只能回应，不能执行游戏行动。"
        "不得声称号感、金钱、任务状态、物品、地点已经改变。"
    )
    state_line = (
        f"当前位置：{state.current_location.name}。"
        f"时段：{state.time.time_period()}。"
    )
    if companion:
        aff = companion.affection
        if aff >= 70:
            rel = "亲密"
        elif aff >= 50:
            rel = "信赖"
        else:
            rel = "普通"
        state_line += f"与{companion.name}的关系：{rel}。"

    # Summary, bounded before retrieval/recent history.
    summary_text = summary.summary[:budget["max_summary_chars"]] if summary else ""
    summary_text = truncate_to_tokens(summary_text, budget["summary_tokens"])

    # Retrieved memories
    retrieved: list[CompanionMemoryRecord] = []
    if memory_store and companion:
        retrieved = memory_store.query(
            "lily", player_utterance,
            location_id=state.current_location.id,
            max_results=budget["max_retrieved_memories"],
        )
        if state.content_mode == "off":
            sensitive = ("性服务", "接客", "交合", "高潮", "体液", "性器", "淫")
            retrieved = [rec for rec in retrieved
                         if not any(word in rec.summary for word in sensitive)]
    memory_lines = []
    included_memory_ids = []
    memory_tokens = 0
    for rec in retrieved:
        line = f"- [{rec.memory_id}] {rec.summary}"
        cost = estimate_tokens(line)
        if memory_tokens + cost > budget["retrieved_memory_tokens"]:
            break
        memory_lines.append(line)
        included_memory_ids.append(rec.memory_id)
        memory_tokens += cost
    memory_text = "\n".join(memory_lines) if memory_lines else "无"

    # Recent turns (last N)
    window = recent_turns[-(budget["max_recent_turns"] * 2):] if recent_turns else []
    recent_text_lines = []
    recent_tokens = 0
    for t in reversed(window):
        line = f"{t.get('role', '')}: {t.get('text', '')}"
        cost = estimate_tokens(line)
        remaining = budget["recent_turn_tokens"] - recent_tokens
        if cost > remaining:
            if not recent_text_lines and remaining > 0:
                recent_text_lines.append(truncate_to_tokens(line, remaining))
            break
        recent_text_lines.append(line)
        recent_tokens += cost
    recent_text_lines.reverse()
    recent_text = "\n".join(recent_text_lines) if recent_text_lines else "无"

    return {
        "system_rules": system_rules,
        "state_snapshot": state_line,
        "summary": summary_text,
        "memories": memory_text,
        "recent_turns": recent_text,
        "utterance": player_utterance,
        "debug_memory_ids": included_memory_ids,
    }


def estimate_tokens(text: str) -> int:
    """Offline DeepSeek-oriented estimate; Chinese≈0.6, ASCII≈0.3 tokens."""
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    other = max(0, len(text) - cjk)
    return max(1, int(cjk * 0.6 + other * 0.3 + 0.999))


def truncate_to_tokens(text: str, max_tokens: int) -> str:
    """Deterministically truncate one optional context section."""
    if not text or max_tokens <= 0:
        return ""
    if estimate_tokens(text) <= max_tokens:
        return text
    low, high = 0, len(text)
    while low < high:
        mid = (low + high + 1) // 2
        if estimate_tokens(text[:mid]) <= max_tokens:
            low = mid
        else:
            high = mid - 1
    return text[:low]


def update_rolling_summary(previous: Optional[ConversationSummary],
                           evicted_turns: list[dict], conversation_id: str,
                           companion_id: str = "lily") -> ConversationSummary:
    """Deterministic offline summary; preserves continuity if AI is unavailable."""
    fragments = []
    if previous and previous.summary:
        fragments.append(previous.summary)
    for turn in evicted_turns:
        text = str(turn.get("text", "")).strip()
        if text:
            fragments.append(f"{turn.get('role', '')}：{text}")
    combined = "；".join(fragments)
    if len(combined) > COMPANION_CONTEXT_BUDGET["max_summary_chars"]:
        combined = combined[-COMPANION_CONTEXT_BUDGET["max_summary_chars"]:]
    covered = evicted_turns[-1].get("turn_id", "") if evicted_turns else (
        previous.covered_until_turn_id if previous else "")
    return ConversationSummary(
        conversation_id=conversation_id,
        companion_id=companion_id,
        covered_until_turn_id=covered,
        summary=combined,
        open_questions=list(previous.open_questions) if previous else [],
        referenced_memory_ids=list(previous.referenced_memory_ids) if previous else [],
        version=(previous.version + 1) if previous else 1,
    )


def extract_memory_candidates(turns: list[dict], location_id: str) -> list[MemoryCandidate]:
    """Conservative local extraction for player claims/promises/open threads."""
    candidates = []
    for turn in turns:
        if turn.get("role") not in ("玩家", "player"):
            continue
        text = str(turn.get("text", "")).strip()
        tid = turn.get("turn_id", "")
        if not text or not tid:
            continue
        if "喜欢" in text:
            candidates.append(MemoryCandidate(
                memory_type="player_preference", summary=text[:200],
                keywords=_simple_keywords(text), source_turn_ids=[tid],
                proposed_importance=2, confidence="player_claim",
                location_id=location_id,
            ))
        elif any(word in text for word in ("答应", "约定", "承诺")):
            candidates.append(MemoryCandidate(
                memory_type="promise", summary=text[:200],
                keywords=_simple_keywords(text), source_turn_ids=[tid],
                proposed_importance=3, confidence="player_claim",
                location_id=location_id,
            ))
        elif text.endswith(("吗", "？", "?")):
            candidates.append(MemoryCandidate(
                memory_type="open_thread", summary=text[:200],
                keywords=_simple_keywords(text), source_turn_ids=[tid],
                proposed_importance=1, confidence="player_claim",
                location_id=location_id,
            ))
    return candidates


def _simple_keywords(text: str) -> list[str]:
    chars = re.findall(r"[\u4e00-\u9fff]", text)
    return list(dict.fromkeys(chars + ["".join(chars[i:i+2]) for i in range(len(chars)-1)]))[:20]
