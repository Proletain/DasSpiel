"""Narration policy — filters context by content mode and privacy."""
from __future__ import annotations
from .context_builder import NarrationRequest


class NarrationPolicy:
    """Filters narration requests based on content mode and privacy constraints."""

    BROTHEL_EVENT_TYPES = {"brothel", "ServiceCompleted", "service_completed",
                           "接客服务", "service_brothel"}
    NSFW_SENSITIVE = {"exposure", "succubus_awaken", "awaken_delta",
                      "reputation_delta"}

    def filter(self, request: NarrationRequest) -> NarrationRequest:
        """Apply content mode policies. Returns a COPY so original stays immutable."""
        from copy import deepcopy
        r = deepcopy(request)
        if r.content_mode == "off":
            return self._filter_off(r)
        elif r.content_mode == "fade_to_black":
            return self._filter_fade(r)
        return r

    def _filter_off(self, r: NarrationRequest) -> NarrationRequest:
        if r.request_type == "fade_to_black":
            r.event = {"type": "filtered", "facts": ["（内容已过滤）"]}
            r.request_type = "scene"
        if "exposure" in r.player_public:
            r.player_public.pop("exposure", None)
        return r

    def _filter_fade(self, r: NarrationRequest) -> NarrationRequest:
        if r.request_type == "fade_to_black":
            r.event["facts"] = [
                f for f in r.event.get("facts", [])
                if "招待" not in f and "接客" not in f
            ]
        return r

    def is_brothel_event(self, event_type: str) -> bool:
        """Check if an event is brothel-related."""
        return event_type in self.BROTHEL_EVENT_TYPES

    def should_skip_narration(self, request: NarrationRequest) -> bool:
        """Whether to skip AI narration entirely for this request."""
        if request.content_mode == "off" and request.request_type == "fade_to_black":
            return True
        return False
