#!/bin/bash

# Скрипт для остановки проекта

echo "🛑 Остановка HR Database Bot..."

docker-compose down

echo "✅ Все контейнеры остановлены"
echo ""
echo "💡 Для полного удаления (включая данные БД):"
echo "   docker-compose down -v"
