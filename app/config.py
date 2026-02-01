"""
Конфигурация приложения
"""
from pydantic_settings import BaseSettings
from pydantic import Field, field_validator
from typing import List, Union
from pathlib import Path


class Settings(BaseSettings):
    # Telegram API credentials
    TELEGRAM_API_ID: int
    TELEGRAM_API_HASH: str
    TELEGRAM_SESSION_NAME: str = "telegram_session"
    TELEGRAM_SESSIONS_DIR: str = "sessions"  # Папка для хранения сессий
    
    # AI Providers
    OPENAI_API_KEY: str = ""
    DEEPSEEK_API_KEY: str = ""
    DEFAULT_AI_PROVIDER: str = "openai"  # или "deepseek"
    
    # CORS (хранится как строка в env, парсится в список)
    CORS_ORIGINS: str = Field(default="http://localhost:3000,http://localhost:5173")
    
    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    
    @field_validator('CORS_ORIGINS', mode='before')
    @classmethod
    def parse_cors_origins(cls, v: Union[str, List[str]]) -> str:
        """Принимает строку или список, всегда возвращает строку"""
        if isinstance(v, list):
            return ','.join(v)
        return v or "http://localhost:3000,http://localhost:5173"
    
    def get_cors_origins_list(self) -> List[str]:
        """Возвращает список CORS origins"""
        return [origin.strip() for origin in self.CORS_ORIGINS.split(',') if origin.strip()]
    
    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()

