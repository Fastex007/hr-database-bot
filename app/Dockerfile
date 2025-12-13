FROM python:3.12-slim

WORKDIR /app

# Установка системных зависимостей
RUN apt-get update && apt-get install -y \
    gcc \
    postgresql-client \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Установка uv для быстрой установки зависимостей
RUN pip install --no-cache-dir uv

# Копируем файлы зависимостей
COPY pyproject.toml ./

# Устанавливаем зависимости через uv
RUN uv pip install --system -r pyproject.toml

# Копируем приложение
COPY . /app/

# Создаем пользователя для запуска приложения
RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app
USER appuser

CMD ["python", "manage.py", "runserver", "0.0.0.0:8013"]
