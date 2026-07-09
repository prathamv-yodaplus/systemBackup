from typing import Optional, List
from dataclasses import dataclass, field


@dataclass
class Error():
    message: str
    type: str
    param: str
    code: int
    additionalProp1: dict = field(default_factory=dict)



# 500,400,404, 501
@dataclass
class ErrorResponse():
    error: Error
    additionalProp1: dict = field(default_factory=dict)


@dataclass
class ValidationError():
    loc: List[str]
    msg: str = ""
    type: str = ""
    input: str = ""
    ctx: dict = field(default_factory=dict)


# 422 — FastAPI's standard validation-error body is {"detail": [ValidationError, ...]}
@dataclass
class HTTPValidationError():
    detail: List[ValidationError] = field(default_factory=list)


@dataclass
class UsageInfo():
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


# The vision model's own structured output — this is what's INSIDE message.content
# once it's parsed as JSON (see parse_json_from_text in visionllm.py); it is not
# part of the OpenAI-compatible transport envelope itself.
@dataclass
class ChatContent():
    detected_doc_type: str = "other"
    hint_doc_type: str = "other"
    hint_confidence: float = 0.0
    fields: dict = field(default_factory=dict)


@dataclass
class ChatMessage():
    role: str
    # The vLLM/OpenAI-compatible API returns this as a raw string (the model's
    # text output, possibly wrapped in <think> tags or code fences) — it is
    # parsed into a ChatContent separately downstream, never delivered as a
    # nested object by the API itself.
    content: str


@dataclass
class ChatCompletionChoice():
    index: int
    message: ChatMessage
    finish_reason: Optional[str] = None


@dataclass
class ChatCompletionResponse():
    id: str
    created: int
    model: str
    choices: List[ChatCompletionChoice]
    usage: UsageInfo
    object: str = "chat.completion"
