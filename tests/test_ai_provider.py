import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from DasSpiel.ai.provider import (
    DeepSeekProvider, UnavailableAIProvider, create_default_provider,
)


class _FakeHTTPResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps(self.payload, ensure_ascii=False).encode("utf-8")


class TestDeepSeekProvider(unittest.TestCase):
    def test_no_key_is_explicitly_unavailable_not_fake(self):
        with tempfile.TemporaryDirectory() as tmp, \
                patch.dict(os.environ, {}, clear=True), \
                patch.object(DeepSeekProvider, "DEFAULT_KEY_FILE", Path(tmp) / "missing.txt"):
            provider = create_default_provider()
        self.assertIsInstance(provider, UnavailableAIProvider)
        self.assertFalse(provider.available)
        self.assertNotIn("fake", provider.provider_id)

    def test_deepseek_request_uses_current_model_and_bearer_key(self):
        provider = DeepSeekProvider(api_key="test-secret", model="deepseek-v4-flash")
        captured = {}

        def fake_urlopen(request, timeout):
            captured["url"] = request.full_url
            captured["auth"] = request.headers.get("Authorization")
            captured["body"] = json.loads(request.data.decode("utf-8"))
            captured["timeout"] = timeout
            return _FakeHTTPResponse({
                "choices": [{"message": {"content": "莉莉轻轻点了点头。"}}]
            })

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            text = provider.generate("system", "user", 3.5)

        self.assertEqual(text, "莉莉轻轻点了点头。")
        self.assertEqual(captured["url"], "https://api.deepseek.com/chat/completions")
        self.assertEqual(captured["auth"], "Bearer test-secret")
        self.assertEqual(captured["body"]["model"], "deepseek-v4-flash")
        self.assertEqual(captured["body"]["thinking"], {"type": "disabled"})
        self.assertEqual(captured["timeout"], 3.5)

    def test_key_is_never_exposed_by_provider_id(self):
        provider = DeepSeekProvider(api_key="very-secret-key")
        self.assertNotIn("very-secret-key", provider.provider_id)

    def test_key_can_be_loaded_from_external_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "deepseek-key.txt"
            path.write_text("file-secret\n", encoding="utf-8")
            with patch.dict(os.environ, {"DEEPSEEK_API_KEY_FILE": str(path)}, clear=True):
                provider = DeepSeekProvider()
        self.assertTrue(provider.available)
        self.assertEqual(provider.credential_source, "key_file")
        self.assertNotIn("file-secret", provider.provider_id)

    def test_environment_key_takes_precedence_over_key_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "deepseek-key.txt"
            path.write_text("file-secret", encoding="utf-8")
            env = {
                "DEEPSEEK_API_KEY": "environment-secret",
                "DEEPSEEK_API_KEY_FILE": str(path),
            }
            with patch.dict(os.environ, env, clear=True):
                provider = DeepSeekProvider()
        self.assertEqual(provider.credential_source, "environment")
        self.assertTrue(provider.available)


if __name__ == "__main__":
    unittest.main()
