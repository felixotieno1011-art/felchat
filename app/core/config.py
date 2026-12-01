from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str
    REDIS_URL: str

    JWT_SECRET: str
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 30

    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-120b"

    HF_TOKEN: str = ""
    HF_EMBEDDING_MODEL: str = "BAAI/bge-small-en-v1.5"
    ENVIRONMENT: str = "development"

    @field_validator("DATABASE_URL")
    @classmethod
    def use_asyncpg_driver(cls, v: str) -> str:
        # Render supplies postgres:// or postgresql://; SQLAlchemy async needs asyncpg
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                return "postgresql+asyncpg://" + v[len(prefix):]
        return v

    @model_validator(mode="after")
    def check_secret(self):
        if self.ENVIRONMENT == "production" and (
            self.JWT_SECRET.startswith("change-me") or len(self.JWT_SECRET) < 32
        ):
            raise ValueError("JWT_SECRET is too weak for production")
        return self


settings = Settings()
