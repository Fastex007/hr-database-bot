# 🚀 Быстрый старт HR Database Bot

## 1️⃣ Получите Telegram Bot Token

1. Откройте Telegram и найдите [@BotFather](https://t.me/BotFather)
2. Отправьте команду `/newbot`
3. Следуйте инструкциям для создания бота
4. Скопируйте полученный токен (выглядит как `123456789:ABCdefGHIjklMNOpqrsTUVwxyz`)

## 2️⃣ Настройте проект

```bash
# Перейдите в директорию проекта
cd hr-database-bot

# Создайте .env файл
cp .env.example .env

# Откройте .env и укажите токен бота
# TELEGRAM_BOT_TOKEN=ваш_токен_здесь
```

## 3️⃣ Запустите проект

```bash
# Запуск всех сервисов (PostgreSQL, Redis, MinIO, Django, Bot)
./start.sh

# Или вручную:
docker-compose up -d
docker-compose exec app python manage.py migrate
```

## 4️⃣ Создайте администратора

```bash
docker-compose exec app python manage.py createsuperuser
```

Укажите:
- Username (например: admin)
- Email (можно пропустить)
- Password (минимум 8 символов)

## 5️⃣ Войдите в админ-панель

1. Откройте http://localhost:8000/admin/
2. Войдите с созданными учетными данными
3. Перейдите в раздел "Пользователи Telegram"

## 6️⃣ Настройте получателей заявок

1. Откройте вашего бота в Telegram
2. Отправьте команду `/start` (это зарегистрирует вас в системе)
3. Вернитесь в админ-панель
4. Найдите себя в списке "Пользователи Telegram"
5. Отметьте галочку "Получатель заявок"
6. Сохраните

## 7️⃣ Тестирование

1. В Telegram отправьте боту `/new_application`
2. Следуйте инструкциям:
   - Введите ID вакансии (например: `VAC-001`)
   - Введите ФИО кандидата (например: `Иванов Иван Иванович`)
   - Напишите комментарий (например: `Соответствует всем требованиям`)
   - Отправьте Word файл с CV

3. Проверьте:
   - Вы должны получить уведомление в Telegram (если вы получатель)
   - Заявка должна появиться в админ-панели

## 📊 Доступные сервисы

- **Django Admin**: http://localhost:8000/admin/
- **API Documentation**: http://localhost:8000/api/docs
- **MinIO Console**: http://localhost:9002/ (minioadmin / minioadmin)

## 🛠 Полезные команды

```bash
# Просмотр логов всех сервисов
./logs.sh

# Просмотр логов конкретного сервиса
./logs.sh bot          # Telegram бот
./logs.sh app          # Django приложение
./logs.sh db           # PostgreSQL
./logs.sh minio        # MinIO

# Остановка проекта
./stop.sh

# Перезапуск
docker-compose restart

# Перезапуск конкретного сервиса
docker-compose restart bot
```

## ❓ Troubleshooting

### Бот не отвечает

```bash
# Проверьте статус
docker-compose ps

# Посмотрите логи
docker-compose logs bot

# Перезапустите бота
docker-compose restart bot
```

### Ошибка "Token is invalid"

- Проверьте, что токен указан правильно в `.env`
- Убедитесь, что нет пробелов в начале/конце токена
- Получите новый токен у @BotFather

### База данных не подключается

```bash
# Проверьте статус БД
docker-compose ps db

# Пересоздайте контейнеры
docker-compose down
docker-compose up -d
```

## 🎉 Готово!

Теперь ваш HR Database Bot полностью настроен и готов к использованию!
