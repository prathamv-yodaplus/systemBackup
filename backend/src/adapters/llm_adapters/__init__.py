import re
import threading
import requests


class LLMAdapter:
    """
    Single thread-safe LLM adapter.
    Import the module-level `adapter` instance everywhere — do not instantiate again.

    Supports two backends, selected at construction:
      "ollama"        — Ollama HTTP API  (LLaVA, Qwen-VL, Mistral, etc.)
      "openai_compat" — OpenAI-compatible API  (Qwen served via vLLM / LM Studio / etc.)

    Thread safety: a Semaphore limits how many calls run concurrently so a
    single local LLM isn't overwhelmed when multiple OCR workers fire at once.
    """

    def __init__(
        self,
        backend: str = "openai_compat",
        model: str = "Qwen/Qwen3-4B-AWQ",
        base_url: str = "http://10.32.26.171:8000",
        max_concurrent: int = 2,
        timeout: int = 300,
    ):
        self.backend  = backend
        self.model    = model
        self.base_url = base_url.rstrip("/")
        self.timeout  = timeout
        self._sem     = threading.Semaphore(max_concurrent)

    @staticmethod
    def _clean(text: str) -> str:
        text = text.strip()
        # Strip reasoning-model <think>...</think> blocks (Qwen3 thinking mode, DeepSeek-R1, etc.)
        text = re.sub(r"<think>.*?</think>", "", text, flags=re.IGNORECASE | re.DOTALL)
        # Handle a still-open <think> with no closing tag (truncated reasoning)
        text = re.sub(r"<think>.*", "", text, flags=re.IGNORECASE | re.DOTALL)
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
        return text.strip()

    def ask(self, prompt: str) -> str:
        with self._sem:
            if self.backend == "ollama":
                return self._clean(self._ollama(prompt))
            if self.backend == "openai_compat":
                return self._clean(self._openai_compat(prompt))
            raise ValueError(f"Unknown backend: {self.backend!r}")

    def is_available(self) -> bool:
        try:
            if self.backend == "ollama":
                r = requests.get(f"{self.base_url}/api/tags", timeout=5)
            else:
                r = requests.get(f"{self.base_url}/v1/models", timeout=5)
            return r.status_code == 200
        except Exception:
            return False

    def _ollama(self, prompt: str) -> str:
        r = requests.post(
            f"{self.base_url}/api/generate",
            json={"model": self.model, "prompt": prompt, "stream": False},
            timeout=self.timeout,
        )
        r.raise_for_status()
        return r.json().get("response", "").strip()

    def _openai_compat(self, prompt: str) -> str:
        r = requests.post(
            f"{self.base_url}/v1/chat/completions",
            json={
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                # Disable Qwen3 thinking mode server-side (vLLM); harmless no-op on backends that ignore it
                "chat_template_kwargs": {"enable_thinking": False},
            },
            timeout=self.timeout,
        )
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"].strip()


adapter = LLMAdapter()
