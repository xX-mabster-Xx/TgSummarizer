"""
Основной модуль для создания сводок
"""
from typing import Optional
from app.ai.providers import AIProvider
from app.ai.openai import OpenAIProvider
from app.ai.deepseek import DeepSeekProvider
from app.models.schemas import AIProvider as AIProviderEnum
import logging

logger = logging.getLogger(__name__)


class SummarizerService:
    """Сервис для создания сводок"""
    
    def __init__(self):
        self.providers: dict[str, AIProvider] = {
            AIProviderEnum.OPENAI: OpenAIProvider(),
            AIProviderEnum.DEEPSEEK: DeepSeekProvider(),
        }
    
    def get_provider(self, provider_name: AIProviderEnum) -> AIProvider:
        """Получение провайдера по имени"""
        provider = self.providers.get(provider_name)
        if not provider or not provider.is_available():
            raise ValueError(f"Provider {provider_name} is not available")
        return provider
    
    async def create_summary(
        self,
        messages_text: str,
        provider: AIProviderEnum = AIProviderEnum.OPENAI,
        custom_prompt: Optional[str] = None,
        previous_summaries: Optional[list[str]] = None
    ) -> str:
        """
        Создание сводки из сообщений
        
        Args:
            messages_text: Отформатированный текст сообщений
            provider: Провайдер AI
            custom_prompt: Кастомный промпт
            previous_summaries: Список предыдущих сводок для контекста
            
        Returns:
            str: Сводка
        """
        ai_provider = self.get_provider(provider)
        
        # Формируем промпт
        prompt = custom_prompt or self._get_default_prompt()
        
        # Если есть предыдущие сводки, добавляем их в контекст
        context = ""
        if previous_summaries:
            context = "\n\nКонтекст предыдущих частей:\n" + "\n\n".join(
                f"Часть {i+1}:\n{summary}" 
                for i, summary in enumerate(previous_summaries)
            )
        
        full_prompt = f"{prompt}{context}\n\nСообщения:\n{messages_text}"
        
        # Создаем сводку
        summary = await ai_provider.summarize(full_prompt)
        return summary
    
    def _get_default_prompt(self) -> str:
        """Получение дефолтного промпта"""
        return """
Создай краткую и информативную сводку по следующим сообщениям из Telegram чата.
Выдели основные темы, важные события и ключевые моменты обсуждения.
Сводка должна быть структурированной и легко читаемой.
"""
    
    def get_available_providers(self) -> list[str]:
        """Получение списка доступных провайдеров"""
        return [
            name for name, provider in self.providers.items()
            if provider.is_available()
        ]


# Глобальный экземпляр сервиса
summarizer_service = SummarizerService()

