from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com/v1"
    deepseek_model: str = "deepseek-chat"
    vlm_fallback_enabled: bool = True
    max_file_size_mb: int = 50
    job_ttl_seconds: int = 3600

    @property
    def vlm_available(self) -> bool:
        return bool(self.deepseek_api_key) and self.vlm_fallback_enabled

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
