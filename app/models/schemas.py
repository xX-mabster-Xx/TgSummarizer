"""
Pydantic схемы для API
"""
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime
from enum import Enum


class AIProvider(str, Enum):
    OPENAI = "openai"
    DEEPSEEK = "deepseek"


class SummarizeRequest(BaseModel):
    """Запрос на создание сводки"""
    chat_id: str  # username или ID чата
    message_limit: Optional[int] = 100  # Количество сообщений для анализа
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None
    ai_provider: AIProvider = AIProvider.OPENAI
    custom_prompt: Optional[str] = None
    chunk_size: Optional[int] = 150  # Размер чанка для потоковой обработки


class SummarizeResponse(BaseModel):
    """Ответ со сводкой"""
    summary: str
    chat_name: str
    messages_analyzed: int
    provider: str
    created_at: datetime


class ChatInfo(BaseModel):
    """Информация о чате"""
    id: str
    title: str
    username: Optional[str] = None
    members_count: Optional[int] = None


class HealthResponse(BaseModel):
    """Статус здоровья сервиса"""
    status: str
    telegram_connected: bool
    ai_providers_available: List[str]


class QRLoginResponse(BaseModel):
    """Ответ с QR-кодом для авторизации"""
    qr_url: str
    qr_code_data: str  # Base64 encoded QR code image


class QRLoginStatusResponse(BaseModel):
    """Статус авторизации через QR-код"""
    authorized: bool
    connected: bool
    requires_password: bool = False
    error: Optional[str] = None


class PasswordRequest(BaseModel):
    """Запрос на ввод пароля для 2FA"""
    password: str


class PasswordResponse(BaseModel):
    """Ответ после ввода пароля"""
    success: bool
    connected: bool
    error: Optional[str] = None


class DialogInfo(BaseModel):
    """Информация о диалоге/чате"""
    id: str
    name: str
    type: str  # "user", "bot", "group", "channel", "supergroup"
    username: Optional[str] = None
    unread_count: int = 0
    last_message_date: Optional[datetime] = None


class DialogsResponse(BaseModel):
    """Ответ со списком диалогов"""
    dialogs: List[DialogInfo]
    has_more: bool
    total_loaded: int


class SummaryHistoryItem(BaseModel):
    """Элемент истории сводок"""
    id: int
    chat_id: str
    chat_name: str
    summary: str
    messages_analyzed: int
    provider: str
    created_at: datetime


class SummaryHistoryResponse(BaseModel):
    """Ответ со списком сводок"""
    summaries: List[SummaryHistoryItem]
    total: int


class AccountInfo(BaseModel):
    """Информация об аккаунте Telegram"""
    account_name: str
    user_id: Optional[int] = None
    username: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    phone: Optional[str] = None
    is_active: bool = False  # Текущий активный аккаунт


class SwitchAccountRequest(BaseModel):
    """Запрос на переключение аккаунта"""
    account_name: str


class AddAccountRequest(BaseModel):
    """Запрос на добавление нового аккаунта"""
    account_name: str

