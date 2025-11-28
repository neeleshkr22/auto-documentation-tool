from functools import lru_cache
from typing import Tuple
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict  # 👈 moved here in v2


class AppSettings(BaseSettings):
    # --- API / Models ---
    openai_api_key: str = Field(default="", env="OPENAI_API_KEY")  # Optional, can be provided dynamically
    whisper_model: str = Field("whisper-1", env="WHISPER_MODEL")
    gpt_model: str = Field("gpt-4o", env="GPT_MODEL")
    temperature: float = Field(0.3, ge=0.0, le=2.0, env="TEMPERATURE")

    # --- Video / Frames ---
    max_frames_per_batch: int = Field(10, ge=1, env="MAX_FRAMES_PER_BATCH")
    max_image_width: int = Field(1920, ge=1, env="MAX_IMAGE_WIDTH")
    max_image_height: int = Field(1080, ge=1, env="MAX_IMAGE_HEIGHT")
    jpeg_quality: int = Field(85, ge=1, le=100, env="JPEG_QUALITY")
    min_frame_interval: float = Field(2.0, gt=0, env="MIN_FRAME_INTERVAL")
    scene_threshold: float = Field(0.3, ge=0.0, le=1.0, env="SCENE_THRESHOLD")

    # --- Transcription ---
    chunk_duration_sec: int = Field(120, ge=10, env="CHUNK_DURATION_SEC")

    # --- Paths ---
    output_root: str = Field("./processed_output", env="OUTPUT_ROOT")

    # Pydantic v2 settings config
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",  # ignore unexpected env vars
    )

    @property
    def max_image_size(self) -> Tuple[int, int]:
        return (self.max_image_width, self.max_image_height)


@lru_cache
def get_settings() -> AppSettings:
    return AppSettings()
