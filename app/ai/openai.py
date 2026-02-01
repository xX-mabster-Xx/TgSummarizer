"""
OpenAI провайдер для создания сводок
"""
from typing import Optional
from openai import AsyncOpenAI
from app.config import settings
from app.ai.providers import AIProvider
import logging

logger = logging.getLogger(__name__)


class OpenAIProvider(AIProvider):
    """Провайдер OpenAI для создания сводок"""
    
    def __init__(self):
        self.api_key = settings.OPENAI_API_KEY
        self.client = None
        if self.api_key:
            self.client = AsyncOpenAI(api_key=self.api_key)
    
    def is_available(self) -> bool:
        """Проверка доступности OpenAI"""
        return bool(self.api_key and self.client)
    
    async def summarize(self, text: str, custom_prompt: Optional[str] = None) -> str:
        """
        Создание сводки с помощью OpenAI
        """
        if not self.is_available():
            raise RuntimeError("OpenAI API key not configured")
        
        try:
            response = await self.client.chat.completions.create(
                model="gpt-4o-mini",  # Используем более доступную модель
                messages=[
                    {
                        "role": "system",
                        "content": "Ты помощник, который создает краткие и информативные сводки по сообщениям из Telegram чатов."
                    },
                    {
                        "role": "user",
                        "content": text
                    }
                ],
                temperature=0.7,
                max_tokens=2000
            )
            
            summary = response.choices[0].message.content
            if not summary:
                raise RuntimeError("OpenAI returned empty response")
            
            logger.info("OpenAI summary created successfully")
            return summary.strip()
            
        except Exception as e:
            logger.error(f"OpenAI API error: {e}")
            raise RuntimeError(f"Failed to create summary with OpenAI: {str(e)}")

