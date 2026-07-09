import base64
import json
import mimetypes
import re
import threading
import requests
from pathlib import Path

from src.config import settings
from src.entity.vision_llm_entity import (
    ChatCompletionResponse, ChatCompletionChoice, ChatMessage, UsageInfo,
    Error, ErrorResponse, ValidationError, HTTPValidationError,
)


class VisionLLMError(Exception):
    def __init__(self, status_code: int, error: ErrorResponse | HTTPValidationError):
        self.status_code = status_code
        self.error = error
        super().__init__(f"Vision LLM request failed  status={status_code}  error={error}")


class VisionLLMAdapter:
    def __init__(
        self,
        backend: str = "openai_compat",
        model: str = settings.VISION_LLM_MODEL,
        base_url: str = settings.VISION_LLM_BASE_URL,
        max_concurrent: int = 2,
    ):
        self.backend  = backend
        self.model    = model
        self.base_url = base_url.rstrip("/")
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

    @staticmethod
    def _parse_stream(r: requests.Response) -> ChatCompletionResponse:
        chat_id, model, created = "", "", 0
        text_parts: list[str] = []
        finish_reason = None
        usage = UsageInfo(0, 0, 0)

        for line in r.iter_lines(decode_unicode=True):
            if not line or not line.startswith("data:"):
                continue
            payload = line[len("data:"):].strip()
            if payload == "[DONE]":
                break

            chunk = json.loads(payload)
            chat_id = chunk.get("id", chat_id)
            model   = chunk.get("model", model)
            created = chunk.get("created", created)

            choices = chunk.get("choices") or []
            if choices:
                delta = choices[0].get("delta") or {}
                text_parts.append(delta.get("content") or "")
                finish_reason = choices[0].get("finish_reason") or finish_reason

            if chunk.get("usage"):
                u = chunk["usage"]
                usage = UsageInfo(
                    prompt_tokens=u.get("prompt_tokens", 0),
                    completion_tokens=u.get("completion_tokens", 0),
                    total_tokens=u.get("total_tokens", 0),
                )

        message = ChatMessage(role="assistant", content="".join(text_parts))
        choice  = ChatCompletionChoice(index=0, message=message, finish_reason=finish_reason)
        return ChatCompletionResponse(id=chat_id, created=created, model=model, choices=[choice], usage=usage)

    @staticmethod
    def _parse_error(status_code: int, data: dict) -> ErrorResponse | HTTPValidationError:
        if status_code == 422 and "detail" in data:
            return HTTPValidationError(detail=[
                ValidationError(
                    loc=d.get("loc", []), msg=d.get("msg", ""),
                    type=d.get("type", ""), input=d.get("input", ""), ctx=d.get("ctx", {}),
                )
                for d in data["detail"]
            ])
        err = data.get("error") or {}
        return ErrorResponse(error=Error(
            message=err.get("message", data.get("detail", "") or ""),
            type=err.get("type", ""),
            param=err.get("param", ""),
            code=err.get("code", status_code),
        ))

    def ask(self, prompt: str, images: Path | list[Path]) -> str:
        if isinstance(images, Path):
            images = [images]

        content = [{"type": "text", "text": prompt}]
        for image in images:
            mime_type = mimetypes.guess_type(image.name)[0] or "image/jpeg"
            image_b64 = base64.b64encode(image.read_bytes()).decode("utf-8")
            content.append({
                "type": "image_url",
                "image_url": {"url": f"data:{mime_type};base64,{image_b64}"},
            })

        with self._sem:
            r = requests.post(
                f"{self.base_url}/v1/chat/completions",
                json={
                    "model": self.model,
                    "messages": [{"role": "user", "content": content}],
                    # Disable Qwen3 thinking mode server-side (vLLM); harmless no-op on backends that ignore it
                    "chat_template_kwargs": {"enable_thinking": False},
                    "stream": True,
                    "stream_options": {"include_usage": True},
                },
                headers={"Accept": "text/event-stream"},
                timeout=None,
                stream=True,
            )

            if not r.ok:
                try:
                    body = r.json()
                except ValueError:
                    body = {"error": {"message": r.text}}
                raise VisionLLMError(r.status_code, self._parse_error(r.status_code, body))

            response = self._parse_stream(r)
            return self._clean(response.choices[0].message.content)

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
