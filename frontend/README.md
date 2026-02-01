# Telegram Summarizer - Frontend

React приложение для создания сводок по Telegram чатам.

## Функционал

- ✅ Выбор аккаунта Telegram
- ✅ Выбор чата из списка с поиском
- ✅ Создание сводок с помощью AI (OpenAI, DeepSeek)
- ✅ История сводок с Markdown рендерингом
- ✅ Красивый современный дизайн

## Установка и запуск

### 1. Установите зависимости

```bash
npm install
```

### 2. Запустите dev сервер

```bash
npm run dev
```

Приложение будет доступно по адресу: http://localhost:5173

### 3. Сборка для production

```bash
npm run build
```

Собранные файлы будут в папке `dist/`

## Настройка

### Переменные окружения

Создайте файл `.env` в корне frontend папки:

```env
VITE_API_URL=http://localhost:8000/api/v1
```

Если не указано, используется прокси из `vite.config.js` (требует запущенный backend на порту 8000).

## Структура проекта

```
frontend/
├── src/
│   ├── components/          # React компоненты
│   │   ├── AccountSelector.jsx    # Выбор аккаунта
│   │   ├── ChatSelector.jsx        # Выбор чата
│   │   ├── SummarizeForm.jsx      # Форма создания сводки
│   │   ├── SummaryResult.jsx      # Отображение результата
│   │   └── SummaryHistory.jsx      # История сводок
│   ├── pages/              # Страницы
│   │   └── SummarizePage.jsx
│   ├── services/           # API клиент
│   │   └── api.js
│   ├── App.jsx
│   └── main.jsx
├── package.json
└── vite.config.js
```

## Технологии

- React 18
- Vite
- Axios
- Marked (для Markdown)
- React Router

## Примечание

Это frontend приложение работает отдельно от FastAPI backend. 
Убедитесь, что backend запущен на порту 8000 для работы API запросов.

