"""
Настройка базы данных
"""
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import declarative_base
from sqlalchemy import Column, Integer, String, DateTime, Text
from datetime import datetime

# Базовый класс для моделей
Base = declarative_base()


class Summary(Base):
    """Модель для сохранения сводок"""
    __tablename__ = "summaries"
    
    id = Column(Integer, primary_key=True, index=True)
    chat_id = Column(String, nullable=False, index=True)
    chat_name = Column(String, nullable=False)
    summary = Column(Text, nullable=False)
    messages_analyzed = Column(Integer, default=0)
    provider = Column(String, nullable=False)
    custom_prompt = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


# Создаем движок БД (SQLite)
DATABASE_URL = "sqlite+aiosqlite:///./summaries.db"

engine = create_async_engine(
    DATABASE_URL,
    echo=False
)

async_session_maker = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False
)


async def init_db():
    """Инициализация БД - создание таблиц"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_db():
    """Получение сессии БД (dependency для FastAPI)"""
    async with async_session_maker() as session:
        try:
            yield session
        finally:
            await session.close()

