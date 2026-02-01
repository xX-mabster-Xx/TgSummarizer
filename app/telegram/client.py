"""
Telegram клиент на основе Telethon
"""
from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError
from telethon.tl.types import User, Chat, Channel
from typing import Optional, List, Tuple, Dict
from datetime import datetime
import logging
import asyncio
import os
from pathlib import Path

from app.config import settings
from app.models.schemas import ChatInfo

logger = logging.getLogger(__name__)


class TelegramService:
    """Сервис для работы с Telegram API с поддержкой нескольких аккаунтов"""
    
    def __init__(self):
        self.clients: Dict[str, TelegramClient] = {}  # Словарь аккаунтов: account_name -> client
        self.current_account: Optional[str] = None  # Текущий активный аккаунт
        self._qr_login_tasks: Dict[str, asyncio.Task] = {}  # Задачи QR-логина по аккаунтам
        self._requires_password: Dict[str, bool] = {}  # Требуется пароль для аккаунта
        self._password_errors: Dict[str, Optional[str]] = {}  # Ошибки паролей
        self._dialogs_loaded: Dict[str, bool] = {}  # Загружены ли диалоги для аккаунта
        self._dialogs_cache: Dict[str, Dict] = {}  # Кеш диалогов по аккаунтам
        
        # Создаем папку для сессий
        self.sessions_dir = Path(settings.TELEGRAM_SESSIONS_DIR)
        self.sessions_dir.mkdir(exist_ok=True)
    
    def _get_session_path(self, account_name: str) -> str:
        """Получает путь к файлу сессии для аккаунта"""
        return str(self.sessions_dir / f"{account_name}.session")
    
    def _get_client(self, account_name: Optional[str] = None) -> Optional[TelegramClient]:
        """Получает клиент для указанного аккаунта или текущего"""
        if account_name is None:
            account_name = self.current_account
        if account_name is None:
            return None
        return self.clients.get(account_name)
    
    async def get_accounts_list(self) -> List[Dict]:
        """Получает список всех аккаунтов"""
        accounts = []
        
        # Проверяем существующие сессии в папке
        for session_file in self.sessions_dir.glob("*.session"):
            account_name = session_file.stem
            client = self.clients.get(account_name)
            
            account_info = {
                "account_name": account_name,
                "user_id": None,
                "username": None,
                "first_name": None,
                "last_name": None,
                "phone": None,
                "is_active": account_name == self.current_account
            }
            
            # Если клиент уже подключен, получаем информацию
            if client and client.is_connected():
                try:
                    me = await client.get_me()
                    account_info["user_id"] = me.id
                    account_info["username"] = getattr(me, 'username', None)
                    account_info["first_name"] = getattr(me, 'first_name', None)
                    account_info["last_name"] = getattr(me, 'last_name', None)
                    account_info["phone"] = getattr(me, 'phone', None)
                except Exception as e:
                    logger.warning(f"Failed to get info for account {account_name}: {e}")
            
            accounts.append(account_info)
        
        return accounts
    
    async def connect(self, account_name: Optional[str] = None) -> bool:
        """
        Подключение к Telegram (попытка использовать существующую сессию)
        
        Args:
            account_name: Имя аккаунта для подключения. Если None, используется первый доступный
        """
        # Если аккаунт не указан, пытаемся найти первый доступный
        if account_name is None:
            session_files = list(self.sessions_dir.glob("*.session"))
            if session_files:
                account_name = session_files[0].stem
            else:
                logger.info("No existing sessions found")
                return False
        
        # Если клиент уже подключен для этого аккаунта
        if account_name in self.clients:
            client = self.clients[account_name]
            if client.is_connected():
                try:
                    if await client.is_user_authorized():
                        self.current_account = account_name
                        await self.load_dialogs(account_name)
                        return True
                except Exception:
                    pass
        
        try:
            session_path = self._get_session_path(account_name)
            client = TelegramClient(
                session_path,
                settings.TELEGRAM_API_ID,
                settings.TELEGRAM_API_HASH
            )
            await client.connect()
            
            # Проверяем авторизацию после подключения
            if await client.is_user_authorized():
                self.clients[account_name] = client
                self.current_account = account_name
                logger.info(f"Connected to Telegram using existing session: {account_name}")
                # Загружаем диалоги для доступа к сущностям
                await self.load_dialogs(account_name)
                return True
            else:
                logger.info(f"No existing session found for {account_name}, login required")
                await client.disconnect()
                return False
        except Exception as e:
            logger.error(f"Failed to connect to Telegram for {account_name}: {e}")
            return False
    
    async def switch_account(self, account_name: str) -> bool:
        """Переключается на указанный аккаунт"""
        if account_name == self.current_account:
            return True
        
        # Подключаемся к новому аккаунту
        return await self.connect(account_name)
    
    async def load_dialogs(self, account_name: Optional[str] = None, force_reload: bool = False):
        """Загружает диалоги для указанного аккаунта"""
        if account_name is None:
            account_name = self.current_account
        if account_name is None:
            raise RuntimeError("No account selected")
        
        client = self._get_client(account_name)
        if not client:
            raise RuntimeError(f"Client not initialized for account: {account_name}")
        
        if not await client.is_user_authorized():
            raise RuntimeError(f"Account {account_name} not authorized")
        
        if self._dialogs_loaded.get(account_name, False) and not force_reload:
            return
        
        try:
            logger.info(f"Loading dialogs for account {account_name}...")
            # Загружаем все диалоги (включая архив)
            dialogs = await client.get_dialogs(limit=None, folder=0)
            archived_dialogs = await client.get_dialogs(limit=None, folder=1)
            
            # Кешируем диалоги для быстрого доступа
            if account_name not in self._dialogs_cache:
                self._dialogs_cache[account_name] = {}
            
            cache = self._dialogs_cache[account_name]
            cache.clear()
            
            for dialog in dialogs + archived_dialogs:
                dialog_id_str = str(dialog.id)
                cache[dialog_id_str] = dialog.entity
                
                # Также кешируем по ID сущности
                if hasattr(dialog.entity, 'id'):
                    entity_id_str = str(dialog.entity.id)
                    cache[entity_id_str] = dialog.entity
                
                # Для пользователей кешируем по user_id
                if hasattr(dialog.entity, 'user_id'):
                    user_id_str = str(dialog.entity.user_id)
                    cache[user_id_str] = dialog.entity
            
            self._dialogs_loaded[account_name] = True
            logger.info(f"Loaded {len(cache)} entities from dialogs for {account_name}")
        except Exception as e:
            logger.error(f"Failed to load dialogs for {account_name}: {e}")
            raise
    
    async def start_qr_login(self, account_name: str) -> Optional[str]:
        """
        Начинает процесс авторизации через QR-код для указанного аккаунта
        
        Args:
            account_name: Имя аккаунта для логина
        
        Returns:
            str: URL для QR-кода или None если уже авторизован
        """
        session_path = self._get_session_path(account_name)
        
        # Если клиент уже существует и авторизован
        if account_name in self.clients:
            client = self.clients[account_name]
            if client.is_connected() and await client.is_user_authorized():
                logger.info(f"Account {account_name} already authorized")
                self.current_account = account_name
                return None
        
        # Создаем новый клиент для этого аккаунта
        client = TelegramClient(
            session_path,
            settings.TELEGRAM_API_ID,
            settings.TELEGRAM_API_HASH
        )
        await client.connect()
        self.clients[account_name] = client
        
        # Проверяем, не авторизованы ли уже
        if await client.is_user_authorized():
            logger.info(f"Account {account_name} already authorized")
            self.current_account = account_name
            await self.load_dialogs(account_name)
            return None
        
        try:
            # Запускаем QR-логин
            qr_login = await client.qr_login()
            logger.info(f"QR login started for account {account_name}")
            # Сохраняем задачу для ожидания
            self._qr_login_tasks[account_name] = asyncio.create_task(
                self._wait_qr_login(account_name, qr_login)
            )
            return qr_login.url
        except SessionPasswordNeededError:
            # Требуется пароль для 2FA
            self._requires_password[account_name] = True
            logger.info(f"Password required for 2FA for account {account_name}")
            raise ValueError("Password required for 2FA")
        except Exception as e:
            error_str = str(e)
            if "password" in error_str.lower() or "Two-steps" in error_str or "two-steps" in error_str:
                # Требуется пароль для 2FA
                self._requires_password[account_name] = True
                logger.info(f"Password required for 2FA for account {account_name} (detected from error)")
                raise ValueError("Password required for 2FA")
            logger.error(f"Failed to start QR login for {account_name}: {e}")
            raise
    
    async def _wait_qr_login(self, account_name: str, qr_login) -> None:
        """Внутренний метод для ожидания завершения QR-логина"""
        try:
            await qr_login.wait()
            logger.info(f"QR code scanned for account {account_name}, checking authorization...")
            
            client = self._get_client(account_name)
            if not client:
                logger.error(f"Client not found for account {account_name}")
                return
            
            # Даем немного времени на обработку
            await asyncio.sleep(1)
            
            # Проверяем статус авторизации
            if await client.is_user_authorized():
                self.current_account = account_name
                # Загружаем диалоги после успешной авторизации
                await self.load_dialogs(account_name)
                logger.info(f"QR login successful for account {account_name}")
            else:
                # Если не авторизован, возможно нужен пароль
                try:
                    await client.get_me()
                    self.current_account = account_name
                    await self.load_dialogs(account_name)
                    logger.info(f"QR login successful for account {account_name} (via get_me)")
                except SessionPasswordNeededError:
                    self._requires_password[account_name] = True
                    logger.info(f"Password required for 2FA after QR scan for {account_name}")
                except Exception as e:
                    error_str = str(e)
                    if "password" in error_str.lower() or "Two-steps" in error_str:
                        self._requires_password[account_name] = True
                        logger.info(f"Password required for 2FA for {account_name} (detected from error)")
                    else:
                        logger.warning(f"Could not verify authorization for {account_name}: {e}")
        except SessionPasswordNeededError:
            self._requires_password[account_name] = True
            logger.info(f"Password required for 2FA for {account_name}")
        except Exception as e:
            error_str = str(e)
            if "password" in error_str.lower() or "Two-steps" in error_str:
                self._requires_password[account_name] = True
                logger.info(f"Password required for 2FA for {account_name} (detected from error)")
            else:
                logger.error(f"QR login failed for {account_name}: {e}")
                raise
    
    async def wait_for_qr_login(self, account_name: str, timeout: int = 120) -> bool:
        """Ожидает завершения авторизации через QR-код"""
        if account_name not in self._qr_login_tasks:
            return False
        
        try:
            await asyncio.wait_for(self._qr_login_tasks[account_name], timeout=timeout)
            return self.current_account == account_name
        except asyncio.TimeoutError:
            logger.warning(f"QR login timeout for {account_name}")
            return False
        except Exception as e:
            logger.error(f"QR login failed for {account_name}: {e}")
            return False
    
    async def check_qr_login_status(self, account_name: str) -> Tuple[bool, bool, Optional[str]]:
        """Проверяет статус авторизации для указанного аккаунта"""
        client = self._get_client(account_name)
        if not client:
            return False, False, "Client not initialized"
        
        try:
            # Сначала проверяем, авторизован ли пользователь
            is_authorized = await client.is_user_authorized()
            
            if is_authorized:
                self.current_account = account_name
                return True, False, None
            
            # Если задача QR-логина завершена, но не авторизован - проверяем, нужен ли пароль
            if account_name in self._qr_login_tasks and self._qr_login_tasks[account_name].done():
                if self._requires_password.get(account_name, False):
                    return False, True, None
                try:
                    await client.get_me()
                    self.current_account = account_name
                    return True, False, None
                except SessionPasswordNeededError:
                    self._requires_password[account_name] = True
                    return False, True, None
                except Exception:
                    pass
            
            # Проверяем, требуется ли пароль (установлен флаг)
            if self._requires_password.get(account_name, False):
                return False, True, None
            
            # Проверяем, есть ли активная задача QR-логина
            if account_name in self._qr_login_tasks and not self._qr_login_tasks[account_name].done():
                return False, False, None
            
            return False, False, None
        except Exception as e:
            logger.error(f"Error checking QR login status for {account_name}: {e}")
            return False, False, str(e)
    
    async def submit_password(self, account_name: str, password: str) -> Tuple[bool, Optional[str]]:
        """Вводит пароль для двухфакторной аутентификации"""
        client = self._get_client(account_name)
        if not client:
            return False, "Client not initialized"
        
        if not self._requires_password.get(account_name, False):
            return False, "Password not required"
        
        try:
            await client.sign_in(password=password)
            self.current_account = account_name
            # Загружаем диалоги после успешной авторизации
            await self.load_dialogs(account_name)
            self._requires_password[account_name] = False
            self._password_errors[account_name] = None
            logger.info(f"Password accepted for account {account_name}, login successful")
            return True, None
        except Exception as e:
            error_msg = str(e)
            self._password_errors[account_name] = error_msg
            logger.error(f"Password submission failed for {account_name}: {e}")
            return False, error_msg
    
    async def disconnect(self, account_name: Optional[str] = None):
        """Отключение от Telegram"""
        if account_name is None:
            account_name = self.current_account
        
        if account_name and account_name in self.clients:
            client = self.clients[account_name]
            await client.disconnect()
            if account_name == self.current_account:
                self.current_account = None
    
    async def disconnect_all(self):
        """Отключает все аккаунты"""
        for account_name in list(self.clients.keys()):
            await self.disconnect(account_name)
        self.clients.clear()
        self.current_account = None
    
    def is_connected(self, account_name: Optional[str] = None) -> bool:
        """Проверка подключения"""
        if account_name is None:
            account_name = self.current_account
        if account_name is None:
            return False
        client = self._get_client(account_name)
        if not client:
            return False
        return client.is_connected() and account_name == self.current_account
    
    async def get_chat_info(self, chat_id: str) -> Optional[ChatInfo]:
        """Получение информации о чате"""
        if not self.is_connected():
            raise RuntimeError("Telegram client not connected")
        
        client = self._get_client()
        if not client:
            raise RuntimeError("No active client")
        
        try:
            entity = await self._get_entity(chat_id)
            
            # Получаем информацию о чате
            if hasattr(entity, 'title'):
                # Это группа или канал
                return ChatInfo(
                    id=str(entity.id),
                    title=entity.title,
                    username=getattr(entity, 'username', None),
                    members_count=getattr(entity, 'participants_count', None)
                )
            else:
                # Это пользователь
                return ChatInfo(
                    id=str(entity.id),
                    title=f"{entity.first_name} {getattr(entity, 'last_name', '')}".strip(),
                    username=getattr(entity, 'username', None),
                    members_count=None
                )
        except Exception as e:
            logger.error(f"Failed to get chat info: {e}")
            return None
    
    async def _get_entity(self, chat_id: str):
        """Вспомогательный метод для получения сущности чата"""
        client = self._get_client()
        if not client:
            raise RuntimeError("No active client")
        
        account_name = self.current_account
        if not account_name:
            raise RuntimeError("No account selected")
        
        # Убеждаемся, что диалоги загружены
        if not self._dialogs_loaded.get(account_name, False):
            await self.load_dialogs(account_name)
        
        # Сначала проверяем кеш диалогов
        cache = self._dialogs_cache.get(account_name, {})
        if chat_id in cache:
            return cache[chat_id]
        
        # Если не нашли в кеше, пробуем найти через итерацию диалогов
        try:
            async for dialog in client.iter_dialogs():
                dialog_id_str = str(dialog.id)
                if dialog_id_str == chat_id:
                    cache[chat_id] = dialog.entity
                    return dialog.entity
                if hasattr(dialog.entity, 'id'):
                    entity_id_str = str(dialog.entity.id)
                    if entity_id_str == chat_id:
                        cache[chat_id] = dialog.entity
                        return dialog.entity
                    if hasattr(dialog.entity, 'user_id'):
                        user_id_str = str(dialog.entity.user_id)
                        if user_id_str == chat_id:
                            cache[chat_id] = dialog.entity
                            return dialog.entity
        except Exception as e:
            logger.warning(f"Dialog iteration failed: {e}")
        
        # Если не нашли через диалоги, пробуем прямые методы
        try:
            return await client.get_entity(chat_id)
        except (ValueError, TypeError) as e:
            try:
                if not chat_id.startswith('-') and chat_id.isdigit():
                    user_id = int(chat_id)
                    try:
                        return await client.get_entity(user_id)
                    except Exception:
                        async for dialog in client.iter_dialogs():
                            if hasattr(dialog.entity, 'id') and str(dialog.entity.id) == chat_id:
                                return dialog.entity
                            if hasattr(dialog.entity, 'user_id') and str(dialog.entity.user_id) == chat_id:
                                return dialog.entity
                        raise ValueError(f"User {user_id} not found in dialogs. Start a conversation with this user first.")
                
                if chat_id.startswith('-100'):
                    channel_id = int(chat_id[4:])
                    return await client.get_entity(channel_id)
                elif chat_id.startswith('-'):
                    chat_id_int = int(chat_id)
                    return await client.get_entity(chat_id_int)
                else:
                    chat_id_int = int(chat_id)
                    return await client.get_entity(chat_id_int)
            except Exception as e2:
                logger.error(f"All methods failed for chat_id {chat_id}: {e2}")
                if not chat_id.startswith('-') and chat_id.isdigit():
                    raise ValueError(
                        f"Cannot find user with ID {chat_id}. "
                        "For personal messages, make sure you have started a conversation with this user."
                    )
                else:
                    raise ValueError(
                        f"Cannot find entity for chat_id: {chat_id}. "
                        "Make sure you are a member of this chat/group/channel."
                    )
    
    async def get_messages(
        self,
        chat_id: str,
        limit: int = 100,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None
    ) -> List[dict]:
        """Получение сообщений из чата"""
        if not self.is_connected():
            raise RuntimeError("Telegram client not connected")
        
        client = self._get_client()
        if not client:
            raise RuntimeError("No active client")
        
        try:
            entity = await self._get_entity(chat_id)
            
            messages = []
            async for message in client.iter_messages(
                entity,
                limit=limit,
                offset_date=date_to,
                reverse=False
            ):
                if date_from and message.date < date_from:
                    continue
                
                msg_dict = {
                    'id': message.id,
                    'text': message.text or '',
                    'date': message.date,
                    'sender_id': message.sender_id,
                }
                
                try:
                    if message.sender:
                        if hasattr(message.sender, 'first_name'):
                            msg_dict['sender'] = f"{message.sender.first_name} {getattr(message.sender, 'last_name', '')}".strip()
                        elif hasattr(message.sender, 'title'):
                            msg_dict['sender'] = message.sender.title
                        else:
                            msg_dict['sender'] = str(message.sender_id)
                    else:
                        msg_dict['sender'] = str(message.sender_id)
                except Exception:
                    msg_dict['sender'] = str(message.sender_id)
                
                messages.append(msg_dict)
            
            logger.info(f"Retrieved {len(messages)} messages from {chat_id}")
            return messages
            
        except Exception as e:
            logger.error(f"Failed to get messages: {e}")
            raise RuntimeError(f"Failed to get messages: {str(e)}")
    
    async def get_dialogs_list(self, limit: int = 50, offset: int = 0, folder: int = 0) -> Tuple[List[dict], bool]:
        """
        Получает список диалогов/чатов с пагинацией
        
        Args:
            limit: Количество диалогов для загрузки
            offset: Смещение для пагинации
            folder: Папка (0 = обычные, 1 = архив)
        
        Returns:
            Tuple[List[dict], bool]: (список диалогов, есть_ли_еще)
        """
        if not self.is_connected():
            raise RuntimeError("Telegram client not connected")
        
        client = self._get_client()
        if not client:
            raise RuntimeError("No active client")
        
        account_name = self.current_account
        if not account_name:
            raise RuntimeError("No account selected")
        
        # Убеждаемся, что диалоги загружены (только для обычной папки)
        if folder == 0 and not self._dialogs_loaded.get(account_name, False):
            await self.load_dialogs(account_name)
        
        try:
            dialogs_list = []
            count = 0
            skipped = 0
            
            async for dialog in client.iter_dialogs(folder=folder):
                # Пропускаем диалоги до offset
                if skipped < offset:
                    skipped += 1
                    continue
                
                # Останавливаемся, если достигли лимита
                if count >= limit:
                    break
                
                dialog_info = self._format_dialog_info(dialog)
                dialogs_list.append(dialog_info)
                count += 1
            
            # Проверяем, есть ли еще диалоги
            has_more = count == limit
            
            logger.info(f"Retrieved {len(dialogs_list)} dialogs (offset={offset}, limit={limit}, folder={folder})")
            return dialogs_list, has_more
            
        except Exception as e:
            logger.error(f"Failed to get dialogs list: {e}")
            raise RuntimeError(f"Failed to get dialogs list: {str(e)}")
    
    async def search_dialogs(self, search_query: str, folder: int = 0, limit: int = 100) -> List[dict]:
        """
        Поиск диалогов по имени или username
        
        Args:
            search_query: Строка для поиска
            folder: Папка (0 = обычные, 1 = архив)
            limit: Максимальное количество результатов
        
        Returns:
            List[dict]: Список найденных диалогов
        """
        if not self.is_connected():
            raise RuntimeError("Telegram client not connected")
        
        client = self._get_client()
        if not client:
            raise RuntimeError("No active client")
        
        account_name = self.current_account
        if not account_name:
            raise RuntimeError("No account selected")
        
        if not search_query or len(search_query.strip()) < 2:
            return []
        
        search_lower = search_query.lower().strip()
        found_dialogs = []
        
        try:
            async for dialog in client.iter_dialogs(folder=folder, limit=None):
                if len(found_dialogs) >= limit:
                    break
                
                # Проверяем имя
                if search_lower in dialog.name.lower():
                    dialog_info = self._format_dialog_info(dialog)
                    found_dialogs.append(dialog_info)
                    continue
                
                # Проверяем username
                entity = dialog.entity
                if hasattr(entity, 'username') and entity.username:
                    if search_lower in entity.username.lower():
                        dialog_info = self._format_dialog_info(dialog)
                        found_dialogs.append(dialog_info)
                        continue
            
            logger.info(f"Found {len(found_dialogs)} dialogs matching '{search_query}'")
            return found_dialogs
            
        except Exception as e:
            logger.error(f"Failed to search dialogs: {e}")
            raise RuntimeError(f"Failed to search dialogs: {str(e)}")
    
    def _format_dialog_info(self, dialog) -> dict:
        """Форматирует информацию о диалоге"""
        dialog_info = {
            'id': str(dialog.id),
            'name': dialog.name,
            'type': 'unknown',
            'username': None,
            'unread_count': dialog.unread_count,
            'last_message_date': dialog.date,
        }
        
        entity = dialog.entity
        
        if isinstance(entity, User):
            if entity.bot:
                dialog_info['type'] = 'bot'
            else:
                dialog_info['type'] = 'user'
            dialog_info['username'] = getattr(entity, 'username', None)
        elif isinstance(entity, Chat):
            dialog_info['type'] = 'group'
            dialog_info['username'] = None
        elif isinstance(entity, Channel):
            if entity.megagroup:
                dialog_info['type'] = 'supergroup'
            else:
                dialog_info['type'] = 'channel'
            dialog_info['username'] = getattr(entity, 'username', None)
        else:
            logger.warning(f"Unknown entity type: {type(entity)} for dialog {dialog.id}")
            dialog_info['type'] = 'unknown'
            dialog_info['username'] = getattr(entity, 'username', None)
        
        if hasattr(entity, 'id'):
            dialog_info['entity_id'] = str(entity.id)
        if hasattr(entity, 'user_id'):
            dialog_info['user_id'] = str(entity.user_id)
        
        return dialog_info


# Глобальный экземпляр сервиса
telegram_service = TelegramService()
