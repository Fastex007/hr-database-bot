#!/bin/bash

# Скрипт для быстрого запуска проекта

set -e

echo "🚀 Запуск HR Database Bot..."

# Проверка наличия .env файла
if [ ! -f .env ]; then
    echo "❌ Файл .env не найден!"
    echo "📝 Создайте файл .env на основе .env.example:"
    echo "   cp .env.example .env"
    echo "   Затем укажите TELEGRAM_BOT_TOKEN в .env файле"
    exit 1
fi

# Проверка наличия TELEGRAM_BOT_TOKEN
if ! grep -q "TELEGRAM_BOT_TOKEN=.*[^[:space:]]" .env || grep -q "TELEGRAM_BOT_TOKEN=your_telegram_bot_token_here" .env; then
    echo "⚠️  TELEGRAM_BOT_TOKEN не указан в .env файле!"
    echo "📝 Получите токен у @BotFather в Telegram и укажите в .env:"
    echo "   TELEGRAM_BOT_TOKEN=your_actual_token_here"
    exit 1
fi

echo "✅ Конфигурация проверена"

# Запуск Docker Compose
echo "🐳 Запуск Docker контейнеров..."
docker-compose up -d

echo "⏳ Ожидание запуска сервисов..."
sleep 10

# Применение миграций
echo "📦 Применение миграций базы данных..."
docker-compose exec -T app python manage.py migrate

echo ""
echo "✅ HR Database Bot успешно запущен!"
echo ""
echo "📊 Доступные сервисы:"
echo "   - Django Admin: http://localhost:8000/admin/"
echo "   - API Docs: http://localhost:8000/api/docs"
echo "   - MinIO Console: http://localhost:9002/ (minioadmin / minioadmin)"
echo ""
echo "💡 Полезные команды:"
echo "   - Создать суперпользователя: docker-compose exec app python manage.py createsuperuser"
echo "   - Просмотр логов: docker-compose logs -f"
echo "   - Остановка: docker-compose down"
echo ""
