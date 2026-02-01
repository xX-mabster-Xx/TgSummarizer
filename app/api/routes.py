"""
API роуты для FastAPI
"""
from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from fastapi.responses import Response, HTMLResponse, StreamingResponse
from typing import List, Optional
from datetime import datetime
import qrcode
import io
import base64
import json
import asyncio
import json
import asyncio

from app.models.schemas import (
    SummarizeRequest,
    SummarizeResponse,
    ChatInfo,
    HealthResponse,
    AIProvider,
    QRLoginResponse,
    QRLoginStatusResponse,
    PasswordRequest,
    PasswordResponse,
    DialogInfo,
    SummaryHistoryItem,
    SummaryHistoryResponse,
    AccountInfo,
    SwitchAccountRequest,
    AddAccountRequest,
    DialogsResponse
)
from app.database import get_db, Summary
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func
from app.telegram.client import telegram_service
from app.telegram.messages import format_messages_for_ai
from app.ai.summarizer import summarizer_service

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """Проверка здоровья сервиса"""
    return HealthResponse(
        status="ok",
        telegram_connected=telegram_service.is_connected(),
        ai_providers_available=summarizer_service.get_available_providers()
    )


@router.post("/summarize", response_model=SummarizeResponse)
async def create_summary(request: SummarizeRequest, db: AsyncSession = Depends(get_db)):
    """
    Создание сводки по чату
    
    Основной endpoint для создания сводки
    """
    try:
        # 1. Получаем сообщения из Telegram
        messages = await telegram_service.get_messages(
            chat_id=request.chat_id,
            limit=request.message_limit,
            date_from=request.date_from,
            date_to=request.date_to
        )
        
        # 2. Форматируем сообщения для AI
        messages_text = format_messages_for_ai(messages)
        
        # 3. Создаем сводку с помощью AI
        summary = await summarizer_service.create_summary(
            messages_text=messages_text,
            provider=request.ai_provider,
            custom_prompt=request.custom_prompt
        )
        
        # Проверяем, что сводка не пустая
        if not summary or not isinstance(summary, str):
            raise HTTPException(
                status_code=500,
                detail="AI provider returned empty or invalid summary"
            )
        
        # 4. Получаем информацию о чате
        chat_info = await telegram_service.get_chat_info(request.chat_id)
        chat_name = chat_info.title if chat_info else request.chat_id
        
        # 5. Сохраняем сводку в БД
        db_summary = Summary(
            chat_id=request.chat_id,
            chat_name=chat_name,
            summary=summary,
            messages_analyzed=len(messages) if messages else 0,
            provider=request.ai_provider.value,
            custom_prompt=request.custom_prompt
        )
        db.add(db_summary)
        await db.commit()
        await db.refresh(db_summary)
        
        return SummarizeResponse(
            summary=summary,
            chat_name=chat_name,
            messages_analyzed=len(messages) if messages else 0,
            provider=request.ai_provider.value,
            created_at=datetime.now()
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/summarize/stream")
async def create_summary_stream(request: SummarizeRequest, db: AsyncSession = Depends(get_db)):
    """
    Создание сводки по чату с потоковой передачей через SSE
    Разбивает большие запросы на окна и отправляет результаты по частям
    """
    async def generate():
        try:
            # Определяем размер окна (чанка) - из запроса или по умолчанию 150 сообщений
            CHUNK_SIZE = request.chunk_size or 150
            # Ограничиваем размер чанка разумными пределами (от 50 до 500)
            CHUNK_SIZE = max(50, min(500, CHUNK_SIZE))
            total_messages_limit = request.message_limit or 100
            
            # 1. Получаем все сообщения из Telegram
            all_messages = await telegram_service.get_messages(
                chat_id=request.chat_id,
                limit=total_messages_limit,
                date_from=request.date_from,
                date_to=request.date_to
            )
            
            if not all_messages:
                yield f"data: {json.dumps({'type': 'error', 'message': 'Нет сообщений для анализа'})}\n\n"
                return
            
            total_messages = len(all_messages)
            
            # Отправляем информацию о начале обработки
            yield f"data: {json.dumps({'type': 'start', 'total_messages': total_messages, 'chunk_size': CHUNK_SIZE})}\n\n"
            
            # 2. Разбиваем сообщения на чанки
            chunks = []
            for i in range(0, total_messages, CHUNK_SIZE):
                chunk = all_messages[i:i + CHUNK_SIZE]
                chunks.append(chunk)
            
            total_chunks = len(chunks)
            
            # 3. Обрабатываем каждый чанк последовательно
            previous_summaries = []
            full_summary_parts = []
            
            for chunk_index, chunk in enumerate(chunks, 1):
                # Отправляем информацию о начале обработки чанка
                yield f"data: {json.dumps({'type': 'chunk_start', 'chunk': chunk_index, 'total_chunks': total_chunks, 'messages_in_chunk': len(chunk)})}\n\n"
                
                # Форматируем сообщения чанка для AI
                messages_text = format_messages_for_ai(chunk)
                
                # Создаем сводку для этого чанка с контекстом предыдущих
                chunk_summary = await summarizer_service.create_summary(
                    messages_text=messages_text,
                    provider=request.ai_provider,
                    custom_prompt=request.custom_prompt,
                    previous_summaries=previous_summaries
                )
                
                if not chunk_summary or not isinstance(chunk_summary, str):
                    yield f"data: {json.dumps({'type': 'error', 'message': f'Ошибка при создании сводки для чанка {chunk_index}'})}\n\n"
                    continue
                
                previous_summaries.append(chunk_summary)
                full_summary_parts.append(chunk_summary)
                
                # Отправляем готовую сводку для этого чанка
                yield f"data: {json.dumps({'type': 'chunk_complete', 'chunk': chunk_index, 'summary': chunk_summary})}\n\n"
                
                # Небольшая задержка для плавности
                await asyncio.sleep(0.1)
            
            # 4. Объединяем все части в финальную сводку
            final_summary = "\n\n---\n\n".join(full_summary_parts)
            
            # 5. Получаем информацию о чате
            chat_info = await telegram_service.get_chat_info(request.chat_id)
            chat_name = chat_info.title if chat_info else request.chat_id
            
            # 6. Сохраняем сводку в БД
            db_summary = Summary(
                chat_id=request.chat_id,
                chat_name=chat_name,
                summary=final_summary,
                messages_analyzed=total_messages,
                provider=request.ai_provider.value,
                custom_prompt=request.custom_prompt
            )
            db.add(db_summary)
            await db.commit()
            await db.refresh(db_summary)
            
            # Отправляем финальный результат
            yield f"data: {json.dumps({'type': 'complete', 'summary': final_summary, 'chat_name': chat_name, 'messages_analyzed': total_messages, 'provider': request.ai_provider.value, 'created_at': datetime.now().isoformat()})}\n\n"
            
        except Exception as e:
            error_msg = str(e)
            yield f"data: {json.dumps({'type': 'error', 'message': error_msg})}\n\n"
    
    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )


@router.get("/chats/{chat_id}", response_model=ChatInfo)
async def get_chat_info(chat_id: str):
    """Получение информации о чате"""
    try:
        chat_info = await telegram_service.get_chat_info(chat_id)
        if not chat_info:
            raise HTTPException(status_code=404, detail="Chat not found")
        return chat_info
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/chats", response_model=DialogsResponse)
async def get_chats_list(
    limit: int = 50,
    offset: int = 0,
    folder: int = 0,  # 0 = обычные, 1 = архив
    search: Optional[str] = None  # Поиск по всем диалогам
):
    """
    Получение списка доступных чатов/диалогов с пагинацией
    
    Args:
        limit: Количество диалогов для загрузки (по умолчанию 50)
        offset: Смещение для пагинации (по умолчанию 0)
        folder: Папка (0 = обычные диалоги, 1 = архив)
        search: Поиск по имени или username (если указан, игнорируются limit и offset)
    """
    try:
        if search:
            # Поиск по всем диалогам
            dialogs = await telegram_service.search_dialogs(
                search_query=search,
                folder=folder,
                limit=limit
            )
            return DialogsResponse(
                dialogs=[DialogInfo(**dialog) for dialog in dialogs],
                has_more=False,  # При поиске не используем пагинацию
                total_loaded=len(dialogs)
            )
        else:
            # Обычная пагинация
            dialogs, has_more = await telegram_service.get_dialogs_list(
                limit=limit,
                offset=offset,
                folder=folder
            )
            return DialogsResponse(
                dialogs=[DialogInfo(**dialog) for dialog in dialogs],
                has_more=has_more,
                total_loaded=len(dialogs)
            )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/providers", response_model=List[str])
async def get_available_providers():
    """Получение списка доступных AI провайдеров"""
    return summarizer_service.get_available_providers()


@router.get("/default-prompt")
async def get_default_prompt():
    """Получение дефолтного промпта для сводок"""
    return {"prompt": summarizer_service._get_default_prompt().strip()}


@router.get("/summaries", response_model=SummaryHistoryResponse)
async def get_summaries_history(
    limit: int = 20,
    offset: int = 0,
    db: AsyncSession = Depends(get_db)
):
    """Получение истории сводок"""
    try:
        # Получаем общее количество
        count_result = await db.execute(select(func.count(Summary.id)))
        total = count_result.scalar() or 0
        
        # Получаем сводки
        result = await db.execute(
            select(Summary)
            .order_by(desc(Summary.created_at))
            .limit(limit)
            .offset(offset)
        )
        summaries = result.scalars().all()
        
        return SummaryHistoryResponse(
            summaries=[
                SummaryHistoryItem(
                    id=s.id,
                    chat_id=s.chat_id,
                    chat_name=s.chat_name,
                    summary=s.summary,
                    messages_analyzed=s.messages_analyzed,
                    provider=s.provider,
                    created_at=s.created_at
                )
                for s in summaries
            ],
            total=total
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))




@router.get("/telegram/accounts", response_model=List[AccountInfo])
async def get_accounts_list():
    """Получение списка всех аккаунтов"""
    try:
        accounts = await telegram_service.get_accounts_list()
        return [AccountInfo(**acc) for acc in accounts]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/telegram/accounts/switch", response_model=dict)
async def switch_account(request: SwitchAccountRequest):
    """Переключение на другой аккаунт"""
    try:
        success = await telegram_service.switch_account(request.account_name)
        if not success:
            raise HTTPException(status_code=400, detail=f"Failed to switch to account: {request.account_name}")
        return {"success": True, "account_name": request.account_name}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/telegram/qr-login", response_model=QRLoginResponse)
async def start_qr_login(
    request: AddAccountRequest,
    background_tasks: BackgroundTasks = None
):
    """
    Начинает процесс авторизации через QR-код для нового аккаунта
    
    Args:
        request: Запрос с именем аккаунта
    """
    try:
        qr_url = await telegram_service.start_qr_login(request.account_name)
        
        if qr_url is None:
            raise HTTPException(
                status_code=400,
                detail="Already authorized or QR login not available"
            )
        
        # Генерируем QR-код изображение
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(qr_url)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        
        # Конвертируем в base64
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        qr_code_data = base64.b64encode(buffer.getvalue()).decode()
        
        # Запускаем фоновую задачу для ожидания авторизации
        if background_tasks:
            background_tasks.add_task(
                telegram_service.wait_for_qr_login,
                request.account_name
            )
        else:
            import asyncio
            asyncio.create_task(
                telegram_service.wait_for_qr_login(request.account_name)
            )
        
        return QRLoginResponse(
            qr_url=qr_url,
            qr_code_data=qr_code_data
        )
    except ValueError as e:
        if "Password required" in str(e):
            raise HTTPException(status_code=400, detail="Password required for 2FA")
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/telegram/qr-login", response_model=QRLoginResponse)
async def start_qr_login_get(account_name: str, background_tasks: BackgroundTasks = None):
    """GET версия для начала QR-логина"""
    request = AddAccountRequest(account_name=account_name)
    return await start_qr_login(request, background_tasks)


@router.get("/telegram/qr-login/status", response_model=QRLoginStatusResponse)
async def get_qr_login_status(account_name: str):
    """
    Проверяет статус авторизации через QR-код для указанного аккаунта
    """
    try:
        authorized, requires_password, error = await telegram_service.check_qr_login_status(account_name)
        return QRLoginStatusResponse(
            authorized=authorized,
            connected=telegram_service.is_connected(account_name),
            requires_password=requires_password,
            error=error
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/telegram/qr-login/password", response_model=PasswordResponse)
async def submit_password(request: PasswordRequest, account_name: str):
    """
    Вводит пароль для двухфакторной аутентификации для указанного аккаунта
    """
    try:
        success, error = await telegram_service.submit_password(account_name, request.password)
        return PasswordResponse(
            success=success,
            connected=telegram_service.is_connected(),
            error=error
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/telegram/qr-login/qr-code")
async def get_qr_code_image():
    """
    Получает QR-код для авторизации в виде изображения
    """
    try:
        qr_url = await telegram_service.start_qr_login()
        
        if qr_url is None:
            raise HTTPException(
                status_code=400,
                detail="Already authorized or QR login not available"
            )
        
        # Генерируем QR-код
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(qr_url)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        
        # Возвращаем как PNG изображение
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        buffer.seek(0)
        
        return Response(content=buffer.getvalue(), media_type="image/png")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/login", response_class=HTMLResponse)
async def login_page(account_name: str = None):
    """
    Веб-страница для авторизации через QR-код
    
    Args:
        account_name: Имя аккаунта для логина. Если не указано, будет запрошено
    """
    # Если account_name не указан, показываем форму выбора имени
    if not account_name:
        html_content = """
        <!DOCTYPE html>
        <html lang="ru">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Добавить аккаунт</title>
            <style>
                * { margin: 0; padding: 0; box-sizing: border-box; }
                body {
                    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
                    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                    min-height: 100vh;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    padding: 20px;
                }
                .container {
                    background: white;
                    border-radius: 20px;
                    padding: 40px;
                    box-shadow: 0 20px 60px rgba(0,0,0,0.3);
                    max-width: 500px;
                    width: 100%;
                }
                h1 { color: #333; margin-bottom: 20px; text-align: center; }
                .form-group { margin-bottom: 20px; }
                label { display: block; margin-bottom: 8px; color: #555; font-weight: 500; }
                input {
                    width: 100%;
                    padding: 12px;
                    border: 2px solid #ddd;
                    border-radius: 8px;
                    font-size: 16px;
                }
                input:focus { outline: none; border-color: #667eea; }
                button {
                    width: 100%;
                    background: #667eea;
                    color: white;
                    border: none;
                    padding: 12px;
                    border-radius: 8px;
                    font-size: 16px;
                    cursor: pointer;
                    margin-top: 10px;
                }
                button:hover { background: #5568d3; }
                .back-link {
                    display: block;
                    text-align: center;
                    margin-top: 20px;
                    color: #667eea;
                    text-decoration: none;
                }
            </style>
        </head>
        <body>
            <div class="container">
                <h1>Добавить аккаунт</h1>
                <form onsubmit="handleSubmit(event)">
                    <div class="form-group">
                        <label for="accountName">Имя аккаунта:</label>
                        <input type="text" id="accountName" placeholder="Например: main, work, personal" required>
                        <small style="color: #666; font-size: 12px; display: block; margin-top: 5px;">
                            Введите уникальное имя для этого аккаунта
                        </small>
                    </div>
                    <button type="submit">Продолжить</button>
                </form>
                <a href="/home" class="back-link">← Вернуться на главную</a>
            </div>
            <script>
                function handleSubmit(e) {
                    e.preventDefault();
                    const accountName = document.getElementById('accountName').value.trim();
                    if (accountName) {
                        window.location.href = `/login?account_name=${encodeURIComponent(accountName)}`;
                    }
                }
            </script>
        </body>
        </html>
        """
        return HTMLResponse(content=html_content)
    
    # Если уже авторизован для этого аккаунта, редирект на главную
    if telegram_service.is_connected(account_name):
        from fastapi.responses import RedirectResponse
        return RedirectResponse(url="/home", status_code=302)
    
    html_content = """
    <!DOCTYPE html>
    <html lang="ru">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Telegram Login - QR Code</title>
        <style>
            * {
                margin: 0;
                padding: 0;
                box-sizing: border-box;
            }
            body {
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                min-height: 100vh;
                display: flex;
                align-items: center;
                justify-content: center;
                padding: 20px;
            }
            .container {
                background: white;
                border-radius: 20px;
                padding: 40px;
                box-shadow: 0 20px 60px rgba(0,0,0,0.3);
                max-width: 500px;
                width: 100%;
                text-align: center;
            }
            h1 {
                color: #333;
                margin-bottom: 10px;
                font-size: 28px;
            }
            .subtitle {
                color: #666;
                margin-bottom: 30px;
                font-size: 14px;
            }
            .qr-container {
                background: #f8f9fa;
                border-radius: 15px;
                padding: 30px;
                margin: 30px 0;
                min-height: 300px;
                display: flex;
                align-items: center;
                justify-content: center;
            }
            .qr-container img {
                max-width: 100%;
                border-radius: 10px;
            }
            .status {
                margin-top: 20px;
                padding: 15px;
                border-radius: 10px;
                font-weight: 500;
            }
            .status.waiting {
                background: #fff3cd;
                color: #856404;
            }
            .status.success {
                background: #d4edda;
                color: #155724;
            }
            .status.error {
                background: #f8d7da;
                color: #721c24;
            }
            .instructions {
                background: #e7f3ff;
                border-left: 4px solid #2196F3;
                padding: 15px;
                margin: 20px 0;
                text-align: left;
                border-radius: 5px;
            }
            .instructions ol {
                margin-left: 20px;
                margin-top: 10px;
            }
            .instructions li {
                margin: 5px 0;
                color: #555;
            }
            button {
                background: #667eea;
                color: white;
                border: none;
                padding: 12px 30px;
                border-radius: 8px;
                font-size: 16px;
                cursor: pointer;
                margin-top: 20px;
                transition: background 0.3s;
            }
            button:hover {
                background: #5568d3;
            }
            button:disabled {
                background: #ccc;
                cursor: not-allowed;
            }
            .hidden {
                display: none;
            }
            .password-form {
                margin-top: 20px;
                text-align: left;
            }
            .password-form input {
                width: 100%;
                padding: 12px;
                border: 2px solid #ddd;
                border-radius: 8px;
                font-size: 16px;
                margin-top: 10px;
            }
            .password-form input:focus {
                outline: none;
                border-color: #667eea;
            }
            .password-form button {
                width: 100%;
                margin-top: 15px;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>🔐 Telegram Авторизация</h1>
            <p class="subtitle" id="subtitle">Отсканируйте QR-код для подключения</p>
            
            <div class="instructions" id="qrInstructions">
                <strong>Инструкция:</strong>
                <ol>
                    <li>Откройте Telegram на телефоне</li>
                    <li>Перейдите в Настройки → Устройства → Связанные устройства</li>
                    <li>Нажмите "Подключить устройство"</li>
                    <li>Отсканируйте QR-код ниже</li>
                </ol>
            </div>
            
            <div class="instructions hidden" id="passwordInstructions">
                <strong>Требуется пароль:</strong>
                <p>Ваш аккаунт защищен двухфакторной аутентификацией. Введите пароль для завершения авторизации.</p>
            </div>
            
            <div class="qr-container" id="qrContainer">
                <div id="loading">Загрузка QR-кода...</div>
                <img id="qrImage" class="hidden" alt="QR Code">
            </div>
            
            <div class="password-form hidden" id="passwordForm">
                <label for="passwordInput"><strong>Пароль 2FA:</strong></label>
                <input type="password" id="passwordInput" placeholder="Введите пароль" autocomplete="off">
                <button onclick="submitPassword()">Отправить пароль</button>
            </div>
            
            <div id="status" class="status waiting hidden"></div>
            
            <button id="refreshBtn" onclick="loadQRCode()" class="hidden">Обновить QR-код</button>
        </div>
        
        <script>
            let checkInterval = null;
            
            async function loadQRCode() {
                const qrContainer = document.getElementById('qrContainer');
                const qrImage = document.getElementById('qrImage');
                const loading = document.getElementById('loading');
                const status = document.getElementById('status');
                const refreshBtn = document.getElementById('refreshBtn');
                
                loading.style.display = 'block';
                qrImage.classList.add('hidden');
                status.classList.add('hidden');
                refreshBtn.disabled = true;
                
                try {
                    const accountName = new URLSearchParams(window.location.search).get('account_name') || '';
                    const url = accountName ? `/api/v1/telegram/qr-login?account_name=${encodeURIComponent(accountName)}` : '/api/v1/telegram/qr-login';
                    const response = await fetch(url);
                    if (response.ok) {
                        const data = await response.json();
                        qrImage.src = 'data:image/png;base64,' + data.qr_code_data;
                        qrImage.classList.remove('hidden');
                        loading.style.display = 'none';
                        
                        status.textContent = 'Ожидание сканирования QR-кода...';
                        status.className = 'status waiting';
                        status.classList.remove('hidden');
                        
                        // Начинаем проверку статуса
                        startStatusCheck();
                    } else if (response.status === 400) {
                        const error = await response.json();
                        if (error.detail.includes('Already authorized')) {
                            status.textContent = '✓ Уже авторизован! Перезагрузите страницу.';
                            status.className = 'status success';
                            status.classList.remove('hidden');
                            loading.style.display = 'none';
                        } else if (error.detail.includes('Password required')) {
                            // Требуется пароль - показываем форму
                            showPasswordForm();
                        } else {
                            throw new Error(error.detail);
                        }
                    } else {
                        throw new Error('Ошибка загрузки QR-кода');
                    }
                } catch (error) {
                    status.textContent = '✗ Ошибка: ' + error.message;
                    status.className = 'status error';
                    status.classList.remove('hidden');
                    loading.style.display = 'none';
                } finally {
                    refreshBtn.disabled = false;
                }
            }
            
            async function checkStatus() {
                try {
                    const accountName = new URLSearchParams(window.location.search).get('account_name') || '';
                    const url = accountName ? `/api/v1/telegram/qr-login/status?account_name=${encodeURIComponent(accountName)}` : '/api/v1/telegram/qr-login/status';
                    const response = await fetch(url);
                    const data = await response.json();
                    
                    console.log('Status check:', data); // Для отладки
                    
                    if (data.authorized && data.connected) {
                        const status = document.getElementById('status');
                        status.textContent = '✓ Авторизация успешна! Перенаправление...';
                        status.className = 'status success';
                        status.classList.remove('hidden');
                        
                        if (checkInterval) {
                            clearInterval(checkInterval);
                        }
                        
                        setTimeout(() => {
                            window.location.href = '/home';
                        }, 2000);
                    } else if (data.requires_password) {
                        // Требуется пароль - показываем форму
                        showPasswordForm();
                        if (checkInterval) {
                            clearInterval(checkInterval);
                        }
                    } else if (data.error) {
                        // Есть ошибка
                        const status = document.getElementById('status');
                        status.textContent = '⚠ ' + data.error;
                        status.className = 'status error';
                        status.classList.remove('hidden');
                    }
                } catch (error) {
                    console.error('Ошибка проверки статуса:', error);
                }
            }
            
            function showPasswordForm() {
                const qrContainer = document.getElementById('qrContainer');
                const qrInstructions = document.getElementById('qrInstructions');
                const passwordInstructions = document.getElementById('passwordInstructions');
                const passwordForm = document.getElementById('passwordForm');
                const subtitle = document.getElementById('subtitle');
                const refreshBtn = document.getElementById('refreshBtn');
                
                qrContainer.classList.add('hidden');
                qrInstructions.classList.add('hidden');
                refreshBtn.classList.add('hidden');
                
                subtitle.textContent = 'Введите пароль для завершения авторизации';
                passwordInstructions.classList.remove('hidden');
                passwordForm.classList.remove('hidden');
                
                const status = document.getElementById('status');
                status.textContent = 'Требуется пароль для двухфакторной аутентификации';
                status.className = 'status waiting';
                status.classList.remove('hidden');
                
                // Фокус на поле ввода
                document.getElementById('passwordInput').focus();
            }
            
            async function submitPassword() {
                const passwordInput = document.getElementById('passwordInput');
                const password = passwordInput.value.trim();
                const status = document.getElementById('status');
                const submitBtn = document.querySelector('#passwordForm button');
                
                if (!password) {
                    status.textContent = '✗ Введите пароль';
                    status.className = 'status error';
                    status.classList.remove('hidden');
                    return;
                }
                
                submitBtn.disabled = true;
                status.textContent = 'Проверка пароля...';
                status.className = 'status waiting';
                status.classList.remove('hidden');
                
                try {
                    const accountName = new URLSearchParams(window.location.search).get('account_name') || '';
                    const url = accountName ? `/api/v1/telegram/qr-login/password?account_name=${encodeURIComponent(accountName)}` : '/api/v1/telegram/qr-login/password';
                    const response = await fetch(url, {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json'
                        },
                        body: JSON.stringify({ password: password })
                    });
                    
                    const data = await response.json();
                    
                    if (data.success && data.connected) {
                        status.textContent = '✓ Пароль принят! Авторизация успешна! Перенаправление...';
                        status.className = 'status success';
                        status.classList.remove('hidden');
                        
                        setTimeout(() => {
                            window.location.href = '/home';
                        }, 2000);
                    } else {
                        status.textContent = '✗ Ошибка: ' + (data.error || 'Неверный пароль');
                        status.className = 'status error';
                        status.classList.remove('hidden');
                        passwordInput.value = '';
                        passwordInput.focus();
                    }
                } catch (error) {
                    status.textContent = '✗ Ошибка: ' + error.message;
                    status.className = 'status error';
                    status.classList.remove('hidden');
                } finally {
                    submitBtn.disabled = false;
                }
            }
            
            // Обработка Enter в поле пароля
            document.addEventListener('DOMContentLoaded', function() {
                const passwordInput = document.getElementById('passwordInput');
                if (passwordInput) {
                    passwordInput.addEventListener('keypress', function(e) {
                        if (e.key === 'Enter') {
                            submitPassword();
                        }
                    });
                }
            });
            
            function startStatusCheck() {
                if (checkInterval) {
                    clearInterval(checkInterval);
                }
                checkInterval = setInterval(checkStatus, 2000);
            }
            
            // Загружаем QR-код при загрузке страницы
            window.onload = loadQRCode;
        </script>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content)


@router.get("/home", response_class=HTMLResponse)
async def home_page():
    """
    Главная страница приложения с формой для создания сводок
    """
    # Проверяем авторизацию
    if not telegram_service.is_connected():
        from fastapi.responses import RedirectResponse
        return RedirectResponse(url="/login", status_code=302)
    
    html_content = """
    <!DOCTYPE html>
    <html lang="ru">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Telegram Summarizer - Главная</title>
        <style>
            * {
                margin: 0;
                padding: 0;
                box-sizing: border-box;
            }
            body {
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                min-height: 100vh;
                padding: 20px;
            }
            .container {
                max-width: 1200px;
                margin: 0 auto;
            }
            header {
                background: white;
                border-radius: 15px;
                padding: 20px 30px;
                margin-bottom: 30px;
                box-shadow: 0 4px 6px rgba(0,0,0,0.1);
                display: flex;
                justify-content: space-between;
                align-items: center;
                flex-wrap: wrap;
                gap: 15px;
            }
            header h1 {
                color: #333;
                font-size: 24px;
            }
            .account-selector {
                display: flex;
                align-items: center;
                gap: 10px;
            }
            .account-selector select {
                padding: 8px 12px;
                border: 2px solid #ddd;
                border-radius: 8px;
                font-size: 14px;
                cursor: pointer;
            }
            .account-selector button {
                padding: 8px 16px;
                background: #667eea;
                color: white;
                border: none;
                border-radius: 8px;
                font-size: 14px;
                cursor: pointer;
            }
            .account-selector button:hover {
                background: #5568d3;
            }
            .status-badge {
                background: #d4edda;
                color: #155724;
                padding: 8px 16px;
                border-radius: 20px;
                font-size: 14px;
                font-weight: 500;
            }
            .main-content {
                background: white;
                border-radius: 15px;
                padding: 40px;
                box-shadow: 0 4px 6px rgba(0,0,0,0.1);
            }
            .form-group {
                margin-bottom: 25px;
            }
            .form-group label {
                display: block;
                margin-bottom: 8px;
                color: #333;
                font-weight: 600;
                font-size: 14px;
            }
            .form-group input,
            .form-group select,
            .form-group textarea,
            .form-group .chat-selector {
                width: 100%;
                padding: 12px;
                border: 2px solid #ddd;
                border-radius: 8px;
                font-size: 16px;
                font-family: inherit;
                transition: border-color 0.3s;
            }
            .chat-selector {
                max-height: 300px;
                overflow-y: auto;
                background: white;
                border: 2px solid #ddd;
                border-radius: 8px;
                margin-top: 8px;
            }
            .chat-item {
                padding: 12px;
                border-bottom: 1px solid #eee;
                cursor: pointer;
                display: flex;
                justify-content: space-between;
                align-items: center;
                transition: background 0.2s;
            }
            .chat-item:hover {
                background: #f8f9fa;
            }
            .chat-item:last-child {
                border-bottom: none;
            }
            .chat-item.selected {
                background: #e7f3ff;
                border-left: 4px solid #667eea;
            }
            .chat-name {
                font-weight: 500;
                color: #333;
            }
            .chat-meta {
                font-size: 12px;
                color: #666;
                display: flex;
                gap: 10px;
                align-items: center;
            }
            .chat-type-badge {
                padding: 2px 8px;
                border-radius: 12px;
                font-size: 11px;
                font-weight: 600;
                text-transform: uppercase;
            }
            .chat-type-badge.user {
                background: #e3f2fd;
                color: #1976d2;
            }
            .chat-type-badge.group {
                background: #f3e5f5;
                color: #7b1fa2;
            }
            .chat-type-badge.channel {
                background: #fff3e0;
                color: #e65100;
            }
            .chat-type-badge.supergroup {
                background: #e8f5e9;
                color: #388e3c;
            }
            .search-box {
                margin-bottom: 10px;
            }
            .search-box input {
                width: 100%;
                padding: 10px;
                border: 2px solid #ddd;
                border-radius: 8px;
                font-size: 14px;
            }
            .empty-state {
                padding: 40px;
                text-align: center;
                color: #666;
            }
            .form-group input:focus,
            .form-group select:focus,
            .form-group textarea:focus {
                outline: none;
                border-color: #667eea;
            }
            .form-group textarea {
                resize: vertical;
                min-height: 100px;
            }
            .form-row {
                display: grid;
                grid-template-columns: 1fr 1fr;
                gap: 20px;
            }
            button {
                background: #667eea;
                color: white;
                border: none;
                padding: 14px 30px;
                border-radius: 8px;
                font-size: 16px;
                font-weight: 600;
                cursor: pointer;
                transition: background 0.3s;
                width: 100%;
            }
            button:hover:not(:disabled) {
                background: #5568d3;
            }
            button:disabled {
                background: #ccc;
                cursor: not-allowed;
            }
            .result-container {
                margin-top: 30px;
                padding: 20px;
                background: #f8f9fa;
                border-radius: 10px;
                border: 1px solid #dee2e6;
                display: none;
            }
            .result-container.show {
                display: block;
            }
            .result-header {
                display: flex;
                justify-content: space-between;
                align-items: center;
                margin-bottom: 15px;
                padding-bottom: 15px;
                border-bottom: 2px solid #dee2e6;
            }
            .result-title {
                font-size: 20px;
                font-weight: 600;
                color: #333;
            }
            .result-meta {
                display: flex;
                gap: 20px;
                font-size: 14px;
                color: #666;
            }
            .result-content {
                line-height: 1.8;
                color: #333;
                font-size: 15px;
            }
            .result-content h1,
            .result-content h2,
            .result-content h3 {
                margin-top: 20px;
                margin-bottom: 10px;
                color: #333;
            }
            .result-content p {
                margin-bottom: 10px;
            }
            .result-content ul,
            .result-content ol {
                margin-left: 20px;
                margin-bottom: 10px;
            }
            .result-content code {
                background: #f4f4f4;
                padding: 2px 6px;
                border-radius: 3px;
                font-family: 'Courier New', monospace;
            }
            .result-content pre {
                background: #f4f4f4;
                padding: 15px;
                border-radius: 5px;
                overflow-x: auto;
                margin-bottom: 10px;
            }
            .result-content blockquote {
                border-left: 4px solid #667eea;
                padding-left: 15px;
                margin-left: 0;
                color: #666;
                font-style: italic;
            }
            .history-section {
                margin-top: 50px;
                padding-top: 30px;
                border-top: 2px solid #dee2e6;
            }
            .history-item {
                background: #f8f9fa;
                border: 1px solid #dee2e6;
                border-radius: 10px;
                padding: 20px;
                margin-bottom: 20px;
                cursor: pointer;
                transition: all 0.3s;
            }
            .history-item:hover {
                box-shadow: 0 4px 6px rgba(0,0,0,0.1);
                transform: translateY(-2px);
            }
            .history-item-header {
                display: flex;
                justify-content: space-between;
                align-items: center;
                margin-bottom: 10px;
            }
            .history-item-title {
                font-weight: 600;
                color: #333;
                font-size: 16px;
            }
            .history-item-meta {
                font-size: 12px;
                color: #666;
                display: flex;
                gap: 15px;
            }
            .history-item-preview {
                color: #666;
                font-size: 14px;
                margin-top: 10px;
                max-height: 60px;
                overflow: hidden;
                text-overflow: ellipsis;
            }
            .history-item.expanded {
                max-height: none;
            }
            .history-item-content {
                margin-top: 15px;
                display: none;
            }
            .history-item.expanded .history-item-content {
                display: block;
            }
            .error {
                background: #f8d7da;
                color: #721c24;
                padding: 15px;
                border-radius: 8px;
                margin-top: 20px;
            }
            .loading {
                text-align: center;
                padding: 20px;
                color: #666;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <header>
                <h1>📊 Telegram Summarizer</h1>
                <div style="display: flex; align-items: center; gap: 15px;">
                    <div class="account-selector">
                        <select id="accountSelect" onchange="switchAccount()">
                            <option value="">Загрузка...</option>
                        </select>
                        <button onclick="window.location.href='/login'">+ Добавить аккаунт</button>
                    </div>
                    <div class="status-badge">✓ Подключено к Telegram</div>
                </div>
            </header>
            
            <div class="main-content">
                <h2 style="margin-bottom: 30px; color: #333;">Создать сводку по чату</h2>
                
                <form id="summarizeForm">
                    <div class="form-group">
                        <label for="chatId">Выберите чат</label>
                        <div style="display: flex; gap: 10px; margin-bottom: 10px;">
                            <button type="button" id="loadChatsBtn" onclick="loadChats()" style="width: auto; padding: 8px 16px; font-size: 14px;">
                                📋 Загрузить список чатов
                            </button>
                            <button type="button" id="toggleManualBtn" onclick="toggleManualInput()" style="width: auto; padding: 8px 16px; font-size: 14px; background: #6c757d;">
                                ✏️ Ввести вручную
                            </button>
                        </div>
                        <div id="chatSelector" style="display: none;">
                            <div class="search-box">
                                <input 
                                    type="text" 
                                    id="chatSearch" 
                                    placeholder="🔍 Поиск по чатам..." 
                                    oninput="filterChats()"
                                >
                            </div>
                            <div class="chat-selector" id="chatList">
                                <div class="empty-state">Нажмите "Загрузить список чатов"</div>
                            </div>
                        </div>
                        <input 
                            type="text" 
                            id="chatId" 
                            name="chatId" 
                            required 
                            placeholder="например: @channel_name или -1001234567890"
                            style="display: block;"
                        >
                    </div>
                    
                    <div class="form-row">
                        <div class="form-group">
                            <label for="messageLimit">Количество сообщений</label>
                            <input 
                                type="number" 
                                id="messageLimit" 
                                name="messageLimit" 
                                value="100" 
                                min="1" 
                                max="1000"
                            >
                        </div>
                        
                        <div class="form-group">
                            <label for="aiProvider">AI Провайдер</label>
                            <select id="aiProvider" name="aiProvider">
                                <option value="openai">OpenAI</option>
                                <option value="deepseek">DeepSeek</option>
                            </select>
                        </div>
                    </div>
                    
                    <div class="form-group">
                        <label for="customPrompt">Кастомный промпт (опционально)</label>
                        <textarea 
                            id="customPrompt" 
                            name="customPrompt" 
                            placeholder="Оставьте пустым для использования дефолтного промпта"
                        ></textarea>
                    </div>
                    
                    <button type="submit" id="submitBtn">Создать сводку</button>
                </form>
                
                <div id="loading" class="loading" style="display: none;">
                    Создание сводки... Это может занять некоторое время.
                </div>
                
                <div id="error" class="error" style="display: none;"></div>
                
                <div id="result" class="result-container">
                    <div class="result-header">
                        <div class="result-title" id="resultTitle"></div>
                        <div class="result-meta" id="resultMeta"></div>
                    </div>
                    <div class="result-content" id="resultContent"></div>
                </div>
                
                <div class="history-section">
                    <h2 style="margin-bottom: 20px; color: #333;">История сводок</h2>
                    <button type="button" id="loadHistoryBtn" onclick="loadHistory()" style="width: auto; margin-bottom: 20px; padding: 10px 20px;">
                        🔄 Обновить историю
                    </button>
                    <div id="historyContainer">
                        <div class="empty-state">Нажмите "Обновить историю" для загрузки</div>
                    </div>
                </div>
            </div>
        </div>
        
        <script src="https://cdn.jsdelivr.net/npm/marked@9.1.6/marked.min.js"></script>
        
        <script>
            let chatsList = [];
            let selectedChatId = null;
            
            const form = document.getElementById('summarizeForm');
            const submitBtn = document.getElementById('submitBtn');
            const loading = document.getElementById('loading');
            const error = document.getElementById('error');
            const result = document.getElementById('result');
            const chatSelector = document.getElementById('chatSelector');
            const chatIdInput = document.getElementById('chatId');
            const chatList = document.getElementById('chatList');
            const chatSearch = document.getElementById('chatSearch');
            
            async function loadChats() {
                const loadBtn = document.getElementById('loadChatsBtn');
                loadBtn.disabled = true;
                loadBtn.textContent = 'Загрузка...';
                chatList.innerHTML = '<div class="empty-state">Загрузка чатов...</div>';
                
                try {
                    const response = await fetch('/api/v1/chats');
                    if (response.ok) {
                        chatsList = await response.json();
                        renderChats(chatsList);
                        chatSelector.style.display = 'block';
                        chatIdInput.style.display = 'none';
                        chatIdInput.required = false;
                    } else {
                        throw new Error('Ошибка загрузки чатов');
                    }
                } catch (err) {
                    chatList.innerHTML = '<div class="empty-state" style="color: #dc3545;">Ошибка загрузки: ' + err.message + '</div>';
                } finally {
                    loadBtn.disabled = false;
                    loadBtn.textContent = '📋 Загрузить список чатов';
                }
            }
            
            function renderChats(chats) {
                if (chats.length === 0) {
                    chatList.innerHTML = '<div class="empty-state">Чаты не найдены</div>';
                    return;
                }
                
                chatList.innerHTML = chats.map(chat => {
                    const typeLabels = {
                        'user': '👤 Пользователь',
                        'group': '👥 Группа',
                        'channel': '📢 Канал',
                        'supergroup': '💬 Супергруппа'
                    };
                    const typeLabel = typeLabels[chat.type] || chat.type;
                    const username = chat.username ? '@' + chat.username : '';
                    const unread = chat.unread_count > 0 ? `(${chat.unread_count})` : '';
                    
                    return `
                        <div class="chat-item" onclick="selectChat('${chat.id}', '${chat.name.replace(/'/g, "\\'")}')">
                            <div>
                                <div class="chat-name">${escapeHtml(chat.name)} ${unread}</div>
                                <div class="chat-meta">
                                    <span class="chat-type-badge ${chat.type}">${typeLabel}</span>
                                    ${username ? '<span>' + username + '</span>' : ''}
                                </div>
                            </div>
                        </div>
                    `;
                }).join('');
            }
            
            function filterChats() {
                const searchTerm = chatSearch.value.toLowerCase();
                const filtered = chatsList.filter(chat => 
                    chat.name.toLowerCase().includes(searchTerm) ||
                    (chat.username && chat.username.toLowerCase().includes(searchTerm))
                );
                renderChats(filtered);
            }
            
            function selectChat(chatId, chatName) {
                selectedChatId = chatId;
                chatIdInput.value = chatId;
                
                // Обновляем визуальное выделение
                document.querySelectorAll('.chat-item').forEach(item => {
                    item.classList.remove('selected');
                    if (item.onclick && item.onclick.toString().includes(chatId)) {
                        item.classList.add('selected');
                    }
                });
                // Также добавляем выделение к элементу, который вызвал функцию
                if (event && event.currentTarget) {
                    event.currentTarget.classList.add('selected');
                }
            }
            
            function toggleManualInput() {
                const isManual = chatIdInput.style.display === 'block';
                chatSelector.style.display = isManual ? 'block' : 'none';
                chatIdInput.style.display = isManual ? 'none' : 'block';
                chatIdInput.required = !isManual;
            }
            
            function escapeHtml(text) {
                const div = document.createElement('div');
                div.textContent = text;
                return div.innerHTML;
            }
            
            async function loadHistory() {
                const loadBtn = document.getElementById('loadHistoryBtn');
                const historyContainer = document.getElementById('historyContainer');
                
                loadBtn.disabled = true;
                loadBtn.textContent = 'Загрузка...';
                historyContainer.innerHTML = '<div class="empty-state">Загрузка истории...</div>';
                
                try {
                    const response = await fetch('/api/v1/summaries?limit=50');
                    if (response.ok) {
                        const data = await response.json();
                        renderHistory(data.summaries);
                    } else {
                        throw new Error('Ошибка загрузки истории');
                    }
                } catch (err) {
                    historyContainer.innerHTML = '<div class="empty-state" style="color: #dc3545;">Ошибка: ' + err.message + '</div>';
                } finally {
                    loadBtn.disabled = false;
                    loadBtn.textContent = '🔄 Обновить историю';
                }
            }
            
            function renderHistory(summaries) {
                const historyContainer = document.getElementById('historyContainer');
                
                if (summaries.length === 0) {
                    historyContainer.innerHTML = '<div class="empty-state">История пуста</div>';
                    return;
                }
                
                historyContainer.innerHTML = summaries.map(summary => {
                    const preview = summary.summary.substring(0, 150) + (summary.summary.length > 150 ? '...' : '');
                    const date = new Date(summary.created_at).toLocaleString('ru-RU');
                    
                    return `
                        <div class="history-item" onclick="toggleHistoryItem(this)">
                            <div class="history-item-header">
                                <div class="history-item-title">${escapeHtml(summary.chat_name)}</div>
                                <div class="history-item-meta">
                                    <span>${summary.provider}</span>
                                    <span>${summary.messages_analyzed} сообщ.</span>
                                    <span>${date}</span>
                                </div>
                            </div>
                            <div class="history-item-preview">${escapeHtml(preview)}</div>
                            <div class="history-item-content">
                                <div class="result-content">${marked.parse(summary.summary)}</div>
                            </div>
                        </div>
                    `;
                }).join('');
            }
            
            function toggleHistoryItem(element) {
                element.classList.toggle('expanded');
            }
            
            // Загружаем историю при загрузке страницы
            window.addEventListener('DOMContentLoaded', () => {
                loadHistory();
            });
            
            form.addEventListener('submit', async (e) => {
                e.preventDefault();
                
                const formData = {
                    chat_id: document.getElementById('chatId').value,
                    message_limit: parseInt(document.getElementById('messageLimit').value),
                    ai_provider: document.getElementById('aiProvider').value,
                    custom_prompt: document.getElementById('customPrompt').value || null
                };
                
                // Скрываем предыдущие результаты
                result.classList.remove('show');
                error.style.display = 'none';
                loading.style.display = 'block';
                submitBtn.disabled = true;
                
                try {
                    const response = await fetch('/api/v1/summarize', {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json'
                        },
                        body: JSON.stringify(formData)
                    });
                    
                    if (response.ok) {
                        const data = await response.json();
                        
                        document.getElementById('resultTitle').textContent = data.chat_name;
                        // Рендерим Markdown
                        document.getElementById('resultContent').innerHTML = marked.parse(data.summary);
                        document.getElementById('resultMeta').innerHTML = `
                            <span>Провайдер: ${data.provider}</span>
                            <span>Сообщений: ${data.messages_analyzed}</span>
                            <span>${new Date(data.created_at).toLocaleString('ru-RU')}</span>
                        `;
                        
                        result.classList.add('show');
                        
                        // Обновляем историю после создания новой сводки
                        loadHistory();
                    } else {
                        const errorData = await response.json();
                        error.textContent = 'Ошибка: ' + (errorData.detail || 'Неизвестная ошибка');
                        error.style.display = 'block';
                    }
                } catch (err) {
                    error.textContent = 'Ошибка: ' + err.message;
                    error.style.display = 'block';
                } finally {
                    loading.style.display = 'none';
                    submitBtn.disabled = false;
                }
            });
            
            // Управление аккаунтами
            async function loadAccounts() {
                try {
                    const response = await fetch('/api/v1/telegram/accounts');
                    if (response.ok) {
                        const accounts = await response.json();
                        const select = document.getElementById('accountSelect');
                        select.innerHTML = '';
                        
                        if (accounts.length === 0) {
                            select.innerHTML = '<option value="">Нет аккаунтов</option>';
                            return;
                        }
                        
                        accounts.forEach(account => {
                            const option = document.createElement('option');
                            option.value = account.account_name;
                            option.textContent = account.account_name + 
                                (account.first_name ? ` (${account.first_name})` : '') +
                                (account.is_active ? ' ✓' : '');
                            option.selected = account.is_active;
                            select.appendChild(option);
                        });
                    }
                } catch (err) {
                    console.error('Ошибка загрузки аккаунтов:', err);
                }
            }
            
            async function switchAccount() {
                const select = document.getElementById('accountSelect');
                const accountName = select.value;
                if (!accountName) return;
                
                try {
                    const response = await fetch('/api/v1/telegram/accounts/switch', {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json'
                        },
                        body: JSON.stringify({ account_name: accountName })
                    });
                    
                    if (response.ok) {
                        // Перезагружаем страницу после переключения
                        window.location.reload();
                    } else {
                        const error = await response.json();
                        alert('Ошибка переключения аккаунта: ' + (error.detail || 'Неизвестная ошибка'));
                    }
                } catch (err) {
                    alert('Ошибка переключения аккаунта: ' + err.message);
                }
            }
            
            // Загружаем аккаунты при загрузке страницы
            window.addEventListener('DOMContentLoaded', loadAccounts);
        </script>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content)

