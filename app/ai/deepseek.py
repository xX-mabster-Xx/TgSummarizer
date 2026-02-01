"""
DeepSeek провайдер для создания сводок
"""
from typing import Optional
import httpx
from app.config import settings
from app.ai.providers import AIProvider
import logging

logger = logging.getLogger(__name__)


class DeepSeekProvider(AIProvider):
    """Провайдер DeepSeek для создания сводок"""
    
    def __init__(self):
        self.api_key = settings.DEEPSEEK_API_KEY
        self.api_url = "https://api.deepseek.com/v1/chat/completions"
    
    def is_available(self) -> bool:
        """Проверка доступности DeepSeek"""
        return bool(self.api_key)
    
    async def summarize(self, text: str, custom_prompt: Optional[str] = None) -> str:
        """
        Создание сводки с помощью DeepSeek
        """
        if not self.is_available():
            raise RuntimeError("DeepSeek API key not configured")
        
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(
                    self.api_url,
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {self.api_key}"
                    },
                    json={
                        "model": "deepseek-chat",
                        "messages": [
                            {
                                "role": "system",
                                "content": "Ты помощник, который создает краткие и информативные сводки по сообщениям из Telegram чатов."
                            },
                            {
                                "role": "user",
                                "content": text
                            }
                        ],
                        "temperature": 0.7,
                        "max_tokens": 2000
                    }
                )
                
                response.raise_for_status()
                data = response.json()
                
                summary = data.get("choices", [{}])[0].get("message", {}).get("content", "")
                if not summary:
                    raise RuntimeError("DeepSeek returned empty response")
                
                logger.info("DeepSeek summary created successfully")
                return summary.strip()
                
        except httpx.HTTPStatusError as e:
            logger.error(f"DeepSeek API HTTP error: {e.response.status_code} - {e.response.text}")
            raise RuntimeError(f"DeepSeek API error: {e.response.status_code}")
        except Exception as e:
            logger.error(f"DeepSeek API error: {e}")
            raise RuntimeError(f"Failed to create summary with DeepSeek: {str(e)}")

