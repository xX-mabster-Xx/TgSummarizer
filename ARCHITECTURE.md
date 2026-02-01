# Архитектура Telegram Summarizer

## Общая схема взаимодействия

```
┌─────────────┐
│   Frontend  │ (React + Vite)
│  (Browser)  │
└──────┬──────┘
       │ HTTP REST API
       ▼
┌─────────────────────────────────────┐
│         FastAPI Backend              │
│  ┌───────────────────────────────┐  │
│  │      API Routes Layer          │  │
│  │  (app/api/routes.py)           │  │
│  └───────┬───────────────┬────────┘  │
│          │               │            │
│          ▼               ▼            │
│  ┌──────────────┐  ┌──────────────┐ │
│  │  Telegram    │  │  AI Module   │ │
│  │  Module      │  │              │ │
│  │              │  │  - OpenAI    │ │
│  │  - Telethon  │  │  - DeepSeek  │ │
│  │  - Messages  │  │  - Summarizer│ │
│  └──────┬───────┘  └──────┬───────┘ │
└─────────┼──────────────────┼─────────┘
          │                  │
          ▼                  ▼
    ┌──────────┐      ┌──────────────┐
    │Telegram  │      │  AI APIs     │
    │  API     │      │  (OpenAI/    │
    │          │      │   DeepSeek)  │
    └──────────┘      └──────────────┘
```

## Поток данных при создании сводки

1. **Frontend** → Пользователь заполняет форму (chat_id, message_limit, ai_provider)
2. **Frontend** → Отправляет POST запрос на `/api/v1/summarize`
3. **API Routes** → Валидирует запрос через Pydantic схемы
4. **Telegram Module** → Получает сообщения из чата через Telethon
5. **Telegram Module** → Форматирует сообщения для AI
6. **AI Module** → Выбирает провайдера (OpenAI/DeepSeek)
7. **AI Module** → Отправляет запрос в AI API с промптом
8. **AI Module** → Получает сводку от AI провайдера
9. **API Routes** → Формирует ответ со сводкой
10. **Frontend** → Отображает сводку пользователю

## Модули

### 1. Telegram Module (`app/telegram/`)
- **`client.py`**: 
  - `TelegramService` - управление подключением к Telegram
  - Методы: `connect()`, `disconnect()`, `get_chat_info()`, `get_messages()`
- **`messages.py`**: 
  - Утилиты для форматирования и фильтрации сообщений
  - `format_messages_for_ai()` - подготовка текста для AI

### 2. AI Module (`app/ai/`)
- **`providers.py`**: 
  - Базовый абстрактный класс `AIProvider`
  - Методы: `summarize()`, `is_available()`
- **`openai.py`**: 
  - `OpenAIProvider` - реализация для OpenAI API
- **`deepseek.py`**: 
  - `DeepSeekProvider` - реализация для DeepSeek API
- **`summarizer.py`**: 
  - `SummarizerService` - основной сервис для создания сводок
  - Управляет выбором провайдера и формированием промптов

### 3. API Module (`app/api/`)
- **`routes.py`**: 
  - FastAPI endpoints:
    - `POST /summarize` - создание сводки
    - `GET /chats/{chat_id}` - информация о чате
    - `GET /providers` - список доступных провайдеров
    - `GET /health` - проверка здоровья сервиса
- **`dependencies.py`**: 
  - Зависимости для dependency injection

### 4. Models (`app/models/`)
- **`schemas.py`**: 
  - Pydantic модели для валидации:
    - `SummarizeRequest` - запрос на сводку
    - `SummarizeResponse` - ответ со сводкой
    - `ChatInfo` - информация о чате
    - `AIProvider` - enum провайдеров

### 5. Frontend (`frontend/`)
- **`src/pages/SummarizePage.jsx`**: 
  - Главная страница с формой
- **`src/components/SummarizeForm.jsx`**: 
  - Форма для ввода параметров сводки
- **`src/components/SummaryResult.jsx`**: 
  - Отображение результата сводки
- **`src/services/api.js`**: 
  - HTTP клиент для взаимодействия с backend

## Конфигурация

- **`app/config.py`**: 
  - Настройки через Pydantic Settings
  - Загружает переменные из `.env`
- **`.env`**: 
  - API ключи и настройки (не коммитится в git)

## Жизненный цикл приложения

1. **Startup** (в `app/main.py`):
   - Подключение к Telegram через `telegram_service.connect()`
   
2. **Runtime**:
   - Обработка API запросов
   - Создание сводок по запросу
   
3. **Shutdown**:
   - Отключение от Telegram через `telegram_service.disconnect()`

## Расширяемость

Архитектура позволяет легко:
- Добавить новые AI провайдеры (наследование от `AIProvider`)
- Добавить новые endpoints (добавление в `routes.py`)
- Изменить логику форматирования сообщений (в `messages.py`)
- Добавить новые фильтры/опции для сводок

