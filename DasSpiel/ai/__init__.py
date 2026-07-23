"""AI narration module — provider interface, context, policy, validator, cache."""
from .provider import (
    AIProvider, FakeAIProvider, DeepSeekProvider, UnavailableAIProvider,
    create_default_provider,
)
from .context_builder import NarrationContextBuilder, NarrationRequest
from .policy import NarrationPolicy
from .prompts import (
    PROMPTS, PROMPT_VERSION, get_system_prompt, render_prompt,
    render_user_prompt,
)
from .validator import NarrationResult
from .cache import NarrationCache
from .service import AIService, NarrationValidator
