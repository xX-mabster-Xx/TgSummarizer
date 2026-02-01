"""
Базовый класс для AI провайдеров
"""
from abc import ABC, abstractmethod
from typing import Optional


class AIProvider(ABC):
    """Абстрактный базовый класс для AI провайдеров"""
    
    @abstractmethod
    async def summarize(self, text: str, custom_prompt: Optional[str] = None) -> str:
        """
        Создание сводки из текста
        
        Args:
            text: Текст для анализа
            custom_prompt: Кастомный промпт (опционально)
            
        Returns:
            str: Сводка
        """
        pass
    
    @abstractmethod
    def is_available(self) -> bool:
        """Проверка доступности провайдера"""
        pass

