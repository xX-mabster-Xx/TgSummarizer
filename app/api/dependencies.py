"""
Зависимости для API endpoints
"""
from app.telegram.client import telegram_service
from app.ai.summarizer import summarizer_service


async def verify_telegram_connection():
    """Проверка подключения к Telegram"""
    if not telegram_service.is_connected():
        raise RuntimeError("Telegram service is not connected")
    return telegram_service

