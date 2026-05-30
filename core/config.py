from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    BOT_TOKEN: str

    DATABASE_URL: str
    REDIS_URL: str

    OPENROUTER_API_KEY: str
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    OPENROUTER_MODEL_FREE: str = "openai/gpt-4o-mini"
    OPENROUTER_MODEL_PRO: str = "openai/gpt-4o"

    FREE_TEXT_LIMIT: int = 20
    FREE_VOICE_LIMIT: int = 5


settings = Settings()
