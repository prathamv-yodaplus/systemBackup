import base64
import mimetypes
import re
import threading
import requests
from pathlib import Path

from src.config import settings


class VisionLLMAdapter:
    def __init__(
        self,
        backend: str = "openai_compat",
        model: str = settings.VISION_LLM_MODEL,
        base_url: str = settings.VISION_LLM_BASE_URL,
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
        # Strip reasoning-model <tool_call>...</tool_call> blocks (Qwen3 thinking mode, DeepSeek-R1, etc.)
        text = re.sub(r"<tool_call>.*?</tool_call>", "", text, flags=re.IGNORECASE | re.DOTALL)
        # Handle a still-open <tool_call> with no closing tag (truncated reasoning)
        text = re.sub(r"<think>.*", "", text, flags=re.IGNORECASE | re.DOTALL)
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
        return text.strip()

    def ask(self, prompt: str, image: Path) -> str:
        mime_type = mimetypes.guess_type(image.name)[0] or "image/jpeg"
        image_b64 = base64.b64encode(image.read_bytes()).decode("utf-8")

        with self._sem:
            r = requests.post(
                f"{self.base_url}/v1/chat/completions",
                json={
                    "model": self.model,
                    "messages": [{
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {"type": "image_url", "image_url": {
                                "url": f"data:{mime_type};base64,{image_b64}"
                            }},
                        ],
                    }],
                    # Disable Qwen3 thinking mode server-side (vLLM); harmless no-op on backends that ignore it
                    "chat_template_kwargs": {"enable_thinking": False},
                },
                timeout=self.timeout,
            )
            r.raise_for_status()
            return self._clean(r.json()["choices"][0]["message"]["content"])

    def is_available(self) -> bool:
        try:
            if self.backend == "ollama":
                r = requests.get(f"{self.base_url}/api/tags", timeout=5)
            else:
                r = requests.get(f"{self.base_url}/v1/models", timeout=5)
            return r.status_code == 200
        except Exception:
            return False

        


vision_adapter = VisionLLMAdapter()
