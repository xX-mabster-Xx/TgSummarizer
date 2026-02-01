"""
Утилиты для работы с сообщениями Telegram
"""
from typing import List, Dict, Optional
from datetime import datetime


def format_messages_for_ai(messages: List[Dict]) -> str:
    """
    Форматирование сообщений для передачи в AI модель
    
    Args:
        messages: Список сообщений из Telegram
        
    Returns:
        str: Отформатированный текст для AI
    """
    if not messages:
        return "Нет сообщений для анализа."
    
    formatted_lines = []
    for msg in messages:
        # Форматируем дату
        date_str = msg.get('date', '').strftime('%Y-%m-%d %H:%M:%S') if msg.get('date') else 'Unknown date'
        
        # Получаем отправителя
        sender = msg.get('sender', 'Unknown')
        
        # Получаем текст сообщения
        text = msg.get('text', '')
        
        # Формируем строку
        formatted_line = f"[{date_str}] {sender}: {text}"
        formatted_lines.append(formatted_line)
    
    return "\n".join(formatted_lines)


def filter_messages_by_date(
    messages: List[Dict],
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None
) -> List[Dict]:
    """
    Фильтрация сообщений по дате
    
    Args:
        messages: Список сообщений
        date_from: Начальная дата (включительно)
        date_to: Конечная дата (включительно)
        
    Returns:
        List[Dict]: Отфильтрованный список сообщений
    """
    if not messages:
        return []
    
    filtered = []
    for msg in messages:
        msg_date = msg.get('date')
        if not msg_date:
            continue
        
        # Проверяем дату начала
        if date_from and msg_date < date_from:
            continue
        
        # Проверяем дату конца
        if date_to and msg_date > date_to:
            continue
        
        filtered.append(msg)
    
    return filtered

