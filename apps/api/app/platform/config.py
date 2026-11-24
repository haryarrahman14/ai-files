"""Environment config. `settings` is one mutable object: read its attributes at call time, never copy them."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    upload_dir: Path = Path("./uploads")
    web_origin: str = "http://localhost:3007"

    llm_base_url: str = "http://127.0.0.1:11434/v1"
    llm_api_key: str = "ollama"
    llm_model: str = "gemma3:12b"
    llm_fallback_model: str = ""  # tried when llm_model fails before its first token; same server
    guard_model: str = ""  # the upload guard's model; empty = llm_model
    embed_model: str = "bge-m3"
    # empty = the embedding model is on the same server as the chat model
    embed_base_url: str = ""
    embed_api_key: str = ""

    max_upload_bytes: int = 20_000_000
    max_unzipped_bytes: int = 200_000_000
    max_image_pixels: int = 50_000_000
    max_message_chars: int = 2000
    chat_rate_per_min: int = 20
    # Cosine similarity a chunk needs before it counts as relevant. Measured on bge-m3 with Indonesian and English
    # customer questions: related scored 0.56-0.74, unrelated 0.28-0.51. Re-measure when the embedding model changes.
    relevance_min: float = 0.53


settings = Settings()
