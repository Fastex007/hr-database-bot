#!/bin/bash

# Скрипт для просмотра логов

SERVICE=${1:-all}

if [ "$SERVICE" = "all" ]; then
    echo "📋 Просмотр логов всех сервисов..."
    docker-compose logs -f
else
    echo "📋 Просмотр логов сервиса: $SERVICE"
    docker-compose logs -f $SERVICE
fi
