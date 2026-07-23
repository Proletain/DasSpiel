"""AI Service — manages narration generation, failover, and caching."""
from __future__ import annotations
import time
from typing import Optional
from .provider import AIProvider, create_default_provider
from .context_builder import NarrationContextBuilder, NarrationRequest
from .policy import NarrationPolicy
from .prompts import PROMPT_VERSION, get_system_prompt, render_user_prompt
from .validator import NarrationResult
from .cache import NarrationCache


class NarrationValidator:
    """Validates AI output for safety and rule boundary violations."""

    FORBIDDEN_WORDS = [
        "获得了", "升级到", "获得经验", "获得金币", "钱币增加了",
        "任务完成", "新的任务", "解锁了", "任务已接取", "已经接下任务",
        "已经前往", "已经到达", "已经移动", "已经使用", "物品已使用",
        "好感增加", "金钱增加", "装备已更换", "已经攻击",
    ]
    MAX_LENGTH = 300

    def validate(self, text: str, request: NarrationRequest) -> NarrationResult:
        """Validate AI output. Returns NarrationResult with safe=False if invalid."""
        if not text or not text.strip():
            return NarrationResult(text="", source="ai",
                                   event_id=request.event_id, safe=False,
                                   fallback_reason="empty response")

        max_len = 800 if request.content_mode == "explicit" else self.MAX_LENGTH
        if len(text) > max_len:
            return NarrationResult(text="", source="ai",
                                   event_id=request.event_id, safe=False,
                                   fallback_reason="response too long")

        # Check for forbidden claims
        for word in self.FORBIDDEN_WORDS:
            if word in text:
                return NarrationResult(text="", source="ai",
                                       event_id=request.event_id, safe=False,
                                       fallback_reason=f"contains forbidden phrase: {word}")

        # NSFW mode: no explicit content
        if request.content_mode == "fade_to_black":
            explicit = ["裸露", "交合", "高潮", "体液", "性器",
                       "插入", "呻吟", "抽插", "淫"]
            for w in explicit:
                if w in text:
                    return NarrationResult(text="", source="ai",
                                           event_id=request.event_id, safe=False,
                                           fallback_reason="explicit content in fade_to_black")

        return NarrationResult(text=text, source="ai",
                               event_id=request.event_id,
                               prompt_version=PROMPT_VERSION, safe=True)


class AIService:
    """Orchestrates AI narration with failover."""

    # Failover constants
    MAX_CONSECUTIVE_FAILURES = 3
    CIRCUIT_BREAKER_MINUTES = 10
    TIMEOUT_SECONDS = 8.0

    def __init__(self, provider: AIProvider = None):
        self.provider: AIProvider = provider or create_default_provider()
        self.policy = NarrationPolicy()
        self.validator = NarrationValidator()
        self.cache = NarrationCache()
        self.context_builder = NarrationContextBuilder()
        self.ai_mode: str = "template"  # "off" | "template" | "online"
        self._consecutive_failures = 0
        self._circuit_open_until = 0.0
        self.last_error_type: str = ""

    @property
    def online_available(self) -> bool:
        return bool(self.provider and self.provider.available)

    @property
    def provider_label(self) -> str:
        return self.provider.provider_id if self.provider else "none"

    # ---------- narration methods ----------

    def narrate_scene(self, state, event) -> NarrationResult:
        req = self.context_builder.build_scene_context(state, event)
        return self._narrate(req)

    def narrate_combat(self, state, event) -> NarrationResult:
        req = self.context_builder.build_combat_context(state, event)
        return self._narrate(req)

    def narrate_npc(self, state, npc_name: str, npc_role: str,
                    event=None) -> NarrationResult:
        req = self.context_builder.build_npc_context(state, npc_name, npc_role, event)
        return self._narrate(req)

    def narrate_npc_with_topic(self, state, npc: dict, topic: str,
                                lewd_val: int, lewd_tier: str,
                                canonical_facts: list[str] | None = None) -> NarrationResult:
        """Enhanced NPC narration with full context."""
        if topic not in npc.get("allowed_topics", []):
            return NarrationResult(
                text="", source="template", safe=True,
                fallback_reason="topic_not_allowed",
            )
        req = self.context_builder.build_npc_topic_context(
            state, npc, topic, lewd_val, lewd_tier, canonical_facts)
        return self._narrate(req)

    def narrate_brothel(self, state, event) -> NarrationResult:
        req = self.context_builder.build_brothel_context(state, event)
        return self._narrate(req)

    def narrate_companion_turn(self, state, player_utterance: str,
                                recent_turns: list | None = None,
                                conversation_id: str = "", turn_id: str = "",
                                summary=None, memory_store=None) -> NarrationResult:
        """Narrate a companion response to player free-form chat."""
        req = self.context_builder.build_companion_chat_context(
            state, player_utterance, recent_turns=recent_turns,
            conversation_id=conversation_id, turn_id=turn_id,
            summary=summary, memory_store=memory_store)
        if self.ai_mode != "online":
            return self._companion_fallback(state, player_utterance)
        if not self.online_available:
            return self._companion_fallback(state, player_utterance,
                                            "provider_unavailable")
        try:
            sys_prompt = get_system_prompt("companion")
            user_prompt = render_user_prompt(req)
            if self._circuit_closed():
                text = self.provider.generate(sys_prompt, user_prompt, self.TIMEOUT_SECONDS)
                result = self.validator.validate(text, req)
                if result.safe:
                    self._consecutive_failures = 0
                    self.last_error_type = ""
                    return result
                self.last_error_type = result.fallback_reason or "validation_failed"
                self._record_failure()
        except Exception as exc:
            self.last_error_type = getattr(self.provider, "last_error_type", "") or type(exc).__name__
            self._record_failure()
        return self._companion_fallback(state, player_utterance,
                                        self.last_error_type or "provider_failed")

    def _companion_fallback(self, state, utterance: str,
                            reason: str = "") -> NarrationResult:
        """Local fallback for companion chat (multi-companion)."""
        from ..engine.multi_companion_narrator import MultiCompanionNarrator
        fn = MultiCompanionNarrator()
        # Determine companion ID from active companion state
        if hasattr(state, '_companion_chat_id') and state._companion_chat_id:
            cid = state._companion_chat_id
        else:
            cid = "lily"
        affection = state.companion.affection if state.companion else 30
        # Also check multi-companion roster
        if cid != "lily" and cid in state.companions:
            affection = state.companions[cid].affection
        location_name = state.current_location.name if state.current_location else "这里"
        text = fn.respond(cid, utterance, affection, location_name)
        return NarrationResult(text=text, source="template", safe=True,
                               fallback_reason=reason)

    # ---------- core logic ----------

    def _narrate(self, request: NarrationRequest) -> NarrationResult:
        # Policy: strip/modify based on content_mode
        request = self.policy.filter(request)

        if self.policy.should_skip_narration(request):
            return NarrationResult(text="", source="template",
                                   event_id=request.event_id, safe=True,
                                   fallback_reason="content_mode=off")

        # 1. Cache hit
        if request.event_id:
            cached = self.cache.get(request.event_id, request.request_type,
                                    PROMPT_VERSION)
            if cached:
                return cached

        # 2. Online AI
        if self.ai_mode == "online" and self.online_available and self._circuit_closed():
            try:
                sys_prompt = get_system_prompt(request.request_type)
                user_prompt = render_user_prompt(request)
                text = self.provider.generate(sys_prompt, user_prompt,
                                              self.TIMEOUT_SECONDS)
                result = self.validator.validate(text, request)
                if result.safe:
                    self._consecutive_failures = 0
                    if request.event_id:
                        self.cache.set(request.event_id, request.request_type,
                                       PROMPT_VERSION, result.text)
                    return result
                else:
                    self._record_failure()
            except Exception as exc:
                self.last_error_type = getattr(self.provider, "last_error_type", "") or type(exc).__name__
                self._record_failure()

        # 3. Template fallback
        from ..engine.narrator import Narrator
        from ..engine.game_state import GameEvent
        tpl = Narrator()
        fake_event = GameEvent(request.request_type,
                               request.event.get("facts", ["..."])[0]
                               if request.event.get("facts") else "")
        text = tpl.describe(fake_event, request.player_public)
        return NarrationResult(text=text, source="template",
                               event_id=request.event_id, safe=True)

    def _circuit_closed(self) -> bool:
        if self._circuit_open_until > time.time():
            return False
        return True

    def _record_failure(self):
        self._consecutive_failures += 1
        if self._consecutive_failures >= self.MAX_CONSECUTIVE_FAILURES:
            self._circuit_open_until = time.time() + self.CIRCUIT_BREAKER_MINUTES * 60

    # ---------- settings ----------

    def set_mode(self, mode: str):
        if mode in ("off", "template", "online"):
            self.ai_mode = mode
            if mode in ("off", "template"):
                self._circuit_open_until = 0

    def to_dict(self) -> dict:
        return {
            "ai_mode": self.ai_mode,
            "narration_cache": self.cache.to_dict(),
            "prompt_versions": {"default": PROMPT_VERSION},
        }

    @classmethod
    def from_dict(cls, d: dict) -> "AIService":
        svc = cls()
        svc.ai_mode = d.get("ai_mode", "template")
        if "narration_cache" in d:
            svc.cache = NarrationCache.from_dict(d["narration_cache"])
        return svc
