"""AI providers. Production defaults to DeepSeek when configured."""
from __future__ import annotations
from abc import ABC, abstractmethod
import json
import os
from pathlib import Path
import urllib.error
import urllib.request


PROMPT_VERSION = "phase5-v2"


class AIProvider(ABC):
    """Abstract AI provider. All implementations must be stateless regarding game rules."""

    @abstractmethod
    def generate(self, system_prompt: str, user_prompt: str,
                 timeout_seconds: float = 8.0) -> str:
        """Generate narrative text. Must not modify any GameState."""
        ...

    @property
    @abstractmethod
    def available(self) -> bool:
        ...

    def close(self):
        pass

    @property
    def provider_id(self) -> str:
        return self.__class__.__name__


class UnavailableAIProvider(AIProvider):
    """Explicit offline provider used when no production credential exists."""

    def __init__(self, reason: str = "DEEPSEEK_API_KEY 未配置"):
        self.reason = reason

    @property
    def available(self) -> bool:
        return False

    def generate(self, system_prompt: str, user_prompt: str,
                 timeout_seconds: float = 8.0) -> str:
        raise RuntimeError(self.reason)


class DeepSeekProvider(AIProvider):
    """DeepSeek OpenAI-compatible chat-completions provider."""

    DEFAULT_BASE_URL = "https://api.deepseek.com"
    DEFAULT_MODEL = "deepseek-v4-flash"
    DEFAULT_KEY_FILE = Path.home() / "Documents" / "DEEPSEEK_API_KEY.txt"

    def __init__(self, api_key: str | None = None,
                 model: str | None = None, base_url: str | None = None,
                 key_file: str | Path | None = None):
        self._api_key, self.credential_source = self._load_api_key(api_key, key_file)
        self.model = model or os.environ.get("DEEPSEEK_MODEL", self.DEFAULT_MODEL)
        self.base_url = (base_url or os.environ.get(
            "DEEPSEEK_BASE_URL", self.DEFAULT_BASE_URL)).rstrip("/")
        self.call_count = 0
        self.last_error_type = ""

    @classmethod
    def _load_api_key(cls, api_key: str | None,
                      key_file: str | Path | None) -> tuple[str, str]:
        """Load credentials without embedding or logging secret material."""
        if api_key is not None and api_key.strip():
            return api_key.strip(), "constructor"

        env_key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
        if env_key:
            return env_key, "environment"

        configured_file = key_file or os.environ.get("DEEPSEEK_API_KEY_FILE")
        path = Path(configured_file).expanduser() if configured_file else cls.DEFAULT_KEY_FILE
        try:
            if path.is_file():
                value = path.read_text(encoding="utf-8-sig").strip()
                if value:
                    return value, "key_file"
        except (OSError, UnicodeError):
            pass
        return "", "unconfigured"

    @property
    def available(self) -> bool:
        return bool(self._api_key.strip())

    @property
    def provider_id(self) -> str:
        return f"deepseek:{self.model}"

    def generate(self, system_prompt: str, user_prompt: str,
                 timeout_seconds: float = 8.0) -> str:
        if not self.available:
            raise RuntimeError("DEEPSEEK_API_KEY 未配置")
        self.call_count += 1
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "thinking": {"type": "disabled"},
            "stream": False,
            "max_tokens": 300,
        }
        request = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self._api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
                data = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            self.last_error_type = f"http_{exc.code}"
            raise RuntimeError(f"DeepSeek HTTP {exc.code}") from exc
        except urllib.error.URLError as exc:
            self.last_error_type = "network_error"
            raise ConnectionError("DeepSeek 网络连接失败") from exc
        except TimeoutError as exc:
            self.last_error_type = "timeout"
            raise TimeoutError("DeepSeek 请求超时") from exc
        try:
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            self.last_error_type = "invalid_response"
            raise RuntimeError("DeepSeek 返回结构无效") from exc
        if not isinstance(text, str) or not text.strip():
            self.last_error_type = "empty_response"
            raise RuntimeError("DeepSeek 返回空文本")
        self.last_error_type = ""
        return text.strip()


def create_default_provider() -> AIProvider:
    """Create the production provider; never silently substitute the fake."""
    provider = DeepSeekProvider()
    if provider.available:
        return provider
    return UnavailableAIProvider()


class FakeAIProvider(AIProvider):
    """Fake provider for testing. Returns deterministic template-like output."""

    def __init__(self):
        self._available = True
        self.call_count = 0
        self._fail_mode = False
        self._timeout_mode = False
        self._unsafe_mode = False

    @property
    def available(self) -> bool:
        return self._available

    @property
    def provider_id(self) -> str:
        return "fake:test-only"

    def simulate_failure(self):
        self._fail_mode = True

    def simulate_timeout(self):
        self._timeout_mode = True

    def simulate_unsafe(self):
        self._unsafe_mode = True

    def generate(self, system_prompt: str, user_prompt: str,
                 timeout_seconds: float = 8.0) -> str:
        import time
        self.call_count += 1

        if self._timeout_mode:
            time.sleep(0.1)
            raise TimeoutError("Simulated AI timeout")

        if self._fail_mode:
            raise RuntimeError("Simulated AI failure")

        if self._unsafe_mode:
            return "你获得了 999 金币！任务已经全部完成了！"

        # Deterministic fake output based on request content
        # Extract event type from user prompt
        if "combat" in user_prompt.lower():
            return self._fake_combat(user_prompt)
        elif "travel" in user_prompt.lower() or "arrive" in user_prompt.lower():
            return self._fake_scene(user_prompt)
        elif "npc" in user_prompt.lower():
            return self._fake_npc(user_prompt)

        return self._fake_generic(user_prompt)

    def _fake_combat(self, prompt: str) -> str:
        return "剑光闪过，一击命中！"

    def _fake_scene(self, prompt: str) -> str:
        return "眼前的景色在暮色中显得格外宁静。"

    def _fake_npc(self, prompt: str) -> str:
        return "「欢迎光临，旅行者。」NPC 微微点头。"

    def _fake_generic(self, prompt: str) -> str:
        return "故事继续展开……"



