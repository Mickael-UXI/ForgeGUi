"""AI providers beside Claude and ChatGPT: free ones, paid ones and models on this computer.

All of them speak OpenAI's Chat Completions format. The addresses and variable names were checked
against litellm 1.114.2 in December 2026; no request was sent to a provider. The app never names
a model by itself, because lists change every month: it asks the provider which ones exist.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Literal

Kind = Literal["free", "paid", "local", "own"]
LOCAL_HOSTS = frozenset(["localhost", "127.0.0.1", "::1"])


@dataclass(frozen=True)
class Provider:
    id: str
    name: str
    address: str
    kind: Kind
    variable: str | None = None  # None: no key is needed
    page: str = ""  # where a key is made
    note: str = ""

    def shown(self) -> dict[str, Any]:
        return asdict(self)


_ALL = (
    Provider("groq", "Groq", "https://api.groq.com/openai/v1", "free", "GROQ_API_KEY",
             "https://console.groq.com/keys", "Very fast. A free plan with daily limits."),
    Provider("gemini", "Gemini", "https://generativelanguage.googleapis.com/v1beta/openai/", "free",
             "GEMINI_API_KEY", "https://aistudio.google.com/apikey",
             "A free plan. Google may use what you send on it to improve its products."),
    Provider("openrouter", "OpenRouter", "https://openrouter.ai/api/v1", "free",
             "OPENROUTER_API_KEY", "https://openrouter.ai/settings/keys",
             "Hundreds of models with one key. Those that end in :free cost nothing."),
    Provider("nvidia", "NVIDIA", "https://integrate.api.nvidia.com/v1", "free", "NVIDIA_NIM_API_KEY",
             "https://build.nvidia.com", "Open models, free to try with limits."),
    Provider("ollama", "Ollama", "http://localhost:11434/v1", "local", None, "https://ollama.com",
             "Runs on this computer. Free, private, and works without internet."),
    Provider("lmstudio", "LM Studio", "http://localhost:1234/v1", "local", None,
             "https://lmstudio.ai", "Runs on this computer. Start its local server first."),
    Provider("mistral", "Mistral", "https://api.mistral.ai/v1", "paid", "MISTRAL_API_KEY",
             "https://console.mistral.ai/api-keys"),
    Provider("deepseek", "DeepSeek", "https://api.deepseek.com/v1", "paid", "DEEPSEEK_API_KEY",
             "https://platform.deepseek.com/api_keys"),
    Provider("xai", "Grok", "https://api.x.ai/v1", "paid", "XAI_API_KEY", "https://console.x.ai"),
    Provider("moonshot", "Kimi", "https://api.moonshot.ai/v1", "paid", "MOONSHOT_API_KEY",
             "https://platform.moonshot.ai/console/api-keys"),
    Provider("qwen", "Qwen", "https://dashscope-intl.aliyuncs.com/compatible-mode/v1", "paid",
             "DASHSCOPE_API_KEY", "https://modelstudio.console.alibabacloud.com"),
    Provider("cerebras", "Cerebras", "https://api.cerebras.ai/v1", "paid", "CEREBRAS_API_KEY",
             "https://cloud.cerebras.ai"),
    Provider("together", "Together", "https://api.together.ai/v1", "paid", "TOGETHERAI_API_KEY",
             "https://api.together.ai/settings/api-keys"),
    Provider("fireworks", "Fireworks", "https://api.fireworks.ai/inference/v1", "paid",
             "FIREWORKS_API_KEY", "https://fireworks.ai/account/api-keys"),
    Provider("sambanova", "SambaNova", "https://api.sambanova.ai/v1", "paid", "SAMBANOVA_API_KEY",
             "https://cloud.sambanova.ai/apis"),
    Provider("deepinfra", "DeepInfra", "https://api.deepinfra.com/v1/openai", "paid",
             "DEEPINFRA_API_KEY", "https://deepinfra.com/dash/api_keys"),
    Provider("own", "Another server", "", "own", "FORGE_OWN_SERVER_API_KEY", "",
             "Any address that speaks OpenAI's Chat Completions format."),
)  # fmt: skip
PROVIDERS: dict[str, Provider] = {provider.id: provider for provider in _ALL}
