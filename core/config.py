from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    BOT_TOKEN: str
    BOT_USERNAME: str = "engspeech_bot"

    DATABASE_URL: str
    REDIS_URL: str

    OPENROUTER_API_KEY: str
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    OPENROUTER_MODEL_FREE: str = "google/gemma-3-12b-it"
    OPENROUTER_MODEL_PRO: str = "openai/gpt-5.4-nano"
    OPENROUTER_MODEL_STT: str = "openai/gpt-audio-mini"
    OPENROUTER_MODEL_TTS: str = "openai/gpt-audio-mini"
    OPENROUTER_MODEL_VISION: str = "openai/gpt-4o"

    FREE_TEXT_LIMIT: int = 5
    FREE_VOICE_LIMIT: int = 2
    # Honeymoon period: first N days after registration get higher limits
    HONEYMOON_DAYS: int = 3
    HONEYMOON_TEXT_LIMIT: int = 20
    HONEYMOON_VOICE_LIMIT: int = 5

    TTS_SERVER_URL: str = ""  # local Chatterbox TTS, e.g. http://localhost:8001

    CRYPTO_BOT_TOKEN: str = ""
    SUPPORT_BOT_TOKEN: str = ""

    OPENAI_API_KEY: str = ""  # for Whisper verbose_json pronunciation scoring

    PLATEGA_MERCHANT_ID: str = ""
    PLATEGA_SECRET: str = ""

    BILLING_ALERT_THRESHOLD: float = 5.0  # USD, alert when balance drops below this


settings = Settings()
