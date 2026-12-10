from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore", populate_by_name=True)
    data_dir: Path = Field(
        default=ROOT / "artifacts/runtime", validation_alias="RETINASCOPE_DATA_DIR"
    )
    models_dir: Path = Field(
        default=ROOT / "artifacts/models/baselines/swin_tiny_cb_asl",
        validation_alias="RETINASCOPE_MODELS_DIR",
    )
    knowledge_dir: Path = Field(
        default=ROOT / "knowledge", validation_alias="RETINASCOPE_KNOWLEDGE_DIR"
    )
    samples_dir: Path = Field(
        default=ROOT / "train/images", validation_alias="RETINASCOPE_SAMPLES_DIR"
    )
    model_file: str = Field(
        default="best_swin_tiny_linear_asl_cb.pth", validation_alias="RETINASCOPE_MODEL_FILE"
    )
    tta: bool = Field(default=True, validation_alias="RETINASCOPE_ENABLE_TTA")
    tta_eval_file: str = Field(
        default="eval_swin_tiny_cb_asl_tta.json", validation_alias="RETINASCOPE_TTA_EVAL_FILE"
    )
    device: str = Field(default="cpu", validation_alias="RETINASCOPE_DEVICE")
    deepseek_api_key: SecretStr = SecretStr("")
    deepseek_api_base_url: str = Field(
        default="https://api.deepseek.com",
        validation_alias=AliasChoices(
            "DEEPSEEK_API_BASE_URL", "DEEPSEEK_API_URL", "deepseek_api_base_url"
        ),
    )
    deepseek_model: str = "deepseek-v4-flash"
    deepseek_timeout: float = Field(default=60, gt=0, le=300)
    consult_timeout_seconds: float = Field(default=195, gt=0, le=900)
    api_key: SecretStr = Field(default=SecretStr(""), validation_alias="RETINASCOPE_API_KEY")
    allowed_hosts: list[str] = Field(
        default=["localhost", "127.0.0.1", "testserver"],
        validation_alias="RETINASCOPE_ALLOWED_HOSTS",
    )
    allowed_origins: list[str] = ["http://127.0.0.1:5173", "http://localhost:5173"]
    embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    embedding_revision: str = "main"
    max_upload_bytes: int = 15 * 1024 * 1024
    max_image_pixels: int = 24_000_000
    max_turns: int = 6

    @field_validator("model_file", "tta_eval_file")
    @classmethod
    def basename_only(cls, value: str) -> str:
        if Path(value).name != value or "\\" in value:
            raise ValueError("Expected an artifact filename, not a path")
        return value

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.data_dir.resolve() / 'retinascope.db'}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
