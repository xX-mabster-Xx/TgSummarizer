"""
FastAPI main application entry point
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from contextlib import asynccontextmanager
from pathlib import Path

from app.config import settings
from app.api import router
from app.telegram.client import telegram_service
from app.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Управление жизненным циклом приложения"""
    # Startup: инициализация БД
    await init_db()
    
    # Startup: пытаемся подключиться к первому доступному аккаунту
    connected = await telegram_service.connect()
    
    # Если не подключен, выводим информацию
    if not connected:
        print("\n" + "="*60)
        print("⚠ Telegram не авторизован!")
        print("="*60)
        print("\nДоступные способы авторизации:")
        print("1. Веб-интерфейс: http://localhost:8000/")
        print("2. API endpoint: POST /api/v1/telegram/qr-login")
        print("\nПриложение запущено, но Telegram не подключен.")
        print("Используйте один из способов выше для авторизации.\n")
    else:
        print(f"\n✓ Подключен к аккаунту: {telegram_service.current_account}\n")
    
    yield
    # Shutdown: отключение от Telegram
    await telegram_service.disconnect_all()


app = FastAPI(
    title="Telegram Summarizer",
    description="API для создания сводок по Telegram чатам",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware для работы с frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.get_cors_origins_list(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Подключение роутов API
app.include_router(router, prefix="/api/v1")

# Health check endpoint (должен быть до catch-all роута)
@app.get("/health")
async def health():
    return {"status": "ok"}

# Настройка статических файлов для React приложения
FRONTEND_DIST = Path(__file__).parent.parent / "frontend" / "dist"

# Отдаем статические файлы (JS, CSS, изображения и т.д.)
if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="assets")
    
    @app.get("/{full_path:path}")
    async def serve_react_app(full_path: str):
        """
        Отдает React приложение для всех не-API роутов.
        React Router будет обрабатывать маршрутизацию на клиенте.
        """
        # Игнорируем запросы к API и health
        if full_path.startswith("api/") or full_path == "health":
            return {"error": "Not found"}
        
        # Проверяем, существует ли файл (для статических ресурсов)
        file_path = FRONTEND_DIST / full_path
        if file_path.exists() and file_path.is_file():
            return FileResponse(str(file_path))
        
        # Для всех остальных запросов отдаем index.html (React Router)
        index_path = FRONTEND_DIST / "index.html"
        if index_path.exists():
            return FileResponse(str(index_path))
        
        return {"error": "Frontend not found"}
else:
    # Если dist не найден, используем старые HTML страницы как fallback
    from app.api.routes import login_page, home_page
    from fastapi.responses import RedirectResponse
    
    app.add_api_route("/login", login_page, methods=["GET"])
    app.add_api_route("/home", home_page, methods=["GET"])
    
    @app.get("/")
    async def root():
        """Главная страница - редирект на /home или /login"""
        if not telegram_service.is_connected():
            return RedirectResponse(url="/login", status_code=302)
        return RedirectResponse(url="/home", status_code=302)

