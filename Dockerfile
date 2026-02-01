# Multi-stage build: сначала собираем frontend, потом backend
FROM node:18-alpine AS frontend-builder

WORKDIR /app/frontend

# Копируем package files
COPY frontend/package*.json ./

# Устанавливаем зависимости
RUN npm ci

# Копируем исходники frontend
COPY frontend/ ./

# Собираем frontend
RUN npm run build

# Backend stage
FROM python:3.11-slim

WORKDIR /app

# Устанавливаем системные зависимости
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Копируем requirements и устанавливаем Python зависимости
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Копируем код приложения
COPY app/ ./app/
COPY run.py .

# Копируем собранный frontend из предыдущего stage
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist

# Создаем директории для сессий и БД
RUN mkdir -p sessions

# Переменные окружения по умолчанию
ENV PYTHONUNBUFFERED=1
ENV HOST=127.0.0.1
ENV PORT=8000

# Открываем порт
EXPOSE 8000

# Запускаем приложение
CMD ["uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"]

