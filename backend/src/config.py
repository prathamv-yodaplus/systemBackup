from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Text LLM (vLLM OpenAI-compatible) — used for OCR-text field extraction
    LLM_MODEL: str    = "Qwen/Qwen3-4B-AWQ"
    LLM_BASE_URL: str = "http://10.32.26.171:8000"

    # Vision LLM — used for image-based extraction (low-confidence OCR fallback)
    VISION_LLM_MODEL: str    = "Qwen/Qwen3-VL-4B-Instruct"
    VISION_LLM_BASE_URL: str = "http://10.32.26.171:8000"


settings = Settings()
