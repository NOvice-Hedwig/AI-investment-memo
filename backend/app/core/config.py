from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    frontend_origin: str = "http://localhost:3000"

    redis_url: str = "redis://localhost:6379/0"
    queue_name: str = "memo-jobs"
    cache_ttl_seconds: int = 1800
    result_ttl_seconds: int = 3600
    poll_interval_seconds: float = 1.5

    openai_api_key: str = ""
    openai_model: str = "gpt-5-mini"
    use_mock_llm: bool = True

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", case_sensitive=False)


settings = Settings()
