# HR Database Bot

Система для приема и обработки заявок на вакансии через Telegram бот.

## Возможности

- Регистрация пользователей через команду `/start` в Telegram боте
- Прием заявок на вакансии с данными:
  - ID вакансии
  - ФИО кандидата
  - Комментарий о соответствии требованиям
  - CV файл (Word документ)
- Хранение CV файлов в MinIO
- Автоматические уведомления получателей о новых заявках
- Django Admin панель для управления пользователями и заявками
- REST API для доступа к данным

## Технологический стек

- **Django 5.x** - веб-фреймворк
- **Django-Ninja** - REST API
- **PostgreSQL** - база данных
- **Redis** - кеш и очереди задач
- **Huey** - фоновые задачи
- **MinIO** - хранилище файлов
- **python-telegram-bot** - Telegram Bot API
- **Docker & Docker Compose** - контейнеризация

## Структура проекта

```
hr-database-bot/
├── app/
│   ├── config/              # Django конфигурация
│   │   ├── settings.py      # Настройки проекта
│   │   ├── urls.py          # URL маршруты
│   │   └── wsgi.py          # WSGI конфигурация
│   ├── core/                # Основное приложение
│   │   ├── models/          # Модели базы данных
│   │   │   ├── user.py      # Модель пользователя Telegram
│   │   │   └── application.py  # Модель заявки
│   │   ├── api/             # REST API endpoints
│   │   │   └── applications.py # API для заявок
│   │   ├── utils/           # Утилиты
│   │   │   └── minio_client.py # Клиент MinIO
│   │   ├── admin.py         # Django Admin конфигурация
│   │   └── apps.py          # Конфигурация приложения
│   ├── telegram_bot/        # Telegram бот
│   │   ├── bot.py           # Основной код бота
│   │   └── notifications.py # Система уведомлений
│   ├── Dockerfile           # Dockerfile для приложения
│   └── manage.py            # Django management команды
├── docker-compose.yml       # Docker Compose конфигурация
├── pyproject.toml          # Python зависимости
├── .env.example            # Пример переменных окружения
└── README.md               # Документация

## Установка и запуск

### Предварительные требования

- Docker и Docker Compose
- Telegram Bot Token (получить у @BotFather)

### Шаги установки

1. **Клонируйте репозиторий или скопируйте файлы проекта**

2. **Создайте файл `.env` на основе `.env.example`**

```bash
cp .env.example .env
```

3. **Укажите токен Telegram бота в `.env`**

Получите токен у [@BotFather](https://t.me/BotFather) и укажите в файле `.env`:

```env
TELEGRAM_BOT_TOKEN=your_actual_bot_token_here
```

4. **Запустите все сервисы через Docker Compose**

```bash
docker-compose up -d
```

Это запустит:
- PostgreSQL (порт 55433)
- Redis (порт 56380)
- MinIO (порты 9000, 9001)
- Django приложение (порт 8000)
- Huey worker
- Telegram Bot

5. **Примените миграции базы данных**

```bash
docker-compose exec app python manage.py migrate
```

6. **Создайте суперпользователя для Django Admin**

```bash
docker-compose exec app python manage.py createsuperuser
```

7. **Проверьте, что все работает**

- Django Admin: http://localhost:8000/admin/
- MinIO Console: http://localhost:9001/ (minioadmin / minioadmin)
- API Docs: http://localhost:8000/api/docs

## Использование

### Telegram Bot

1. **Регистрация пользователя**
   - Отправьте `/start` боту
   - Пользователь будет автоматически зарегистрирован в системе

2. **Создание заявки**
   - Отправьте `/new_application` боту
   - Следуйте инструкциям бота:
     1. Укажите ID вакансии
     2. Укажите ФИО кандидата
     3. Напишите комментарий о соответствии требованиям
     4. Отправьте CV файл (Word документ)

3. **Отмена операции**
   - Отправьте `/cancel` для отмены текущей операции

### Django Admin

1. Откройте http://localhost:8000/admin/
2. Войдите под суперпользователем
3. Управление:
   - **Пользователи Telegram**: просмотр, редактирование, назначение получателей
   - **Заявки**: просмотр всех заявок, изменение статуса, добавление комментариев

### Назначение получателей

Чтобы пользователь получал уведомления о новых заявках:

1. Откройте Django Admin
2. Перейдите в раздел "Пользователи Telegram"
3. Найдите нужного пользователя
4. Отметьте галочку "Получатель заявок"
5. Сохраните изменения

Теперь этот пользователь будет получать уведомления в Telegram при создании новых заявок.

## API Endpoints

- `GET /api/applications/{id}/download-cv/` - Скачать CV файл заявки

## Мониторинг логов

```bash
# Все сервисы
docker-compose logs -f

# Только Django приложение
docker-compose logs -f app

# Только Telegram бот
docker-compose logs -f bot

# Только Huey worker
docker-compose logs -f huey
```

## Остановка и перезапуск

```bash
# Остановить все сервисы
docker-compose down

# Остановить и удалить volumes (БД будет очищена!)
docker-compose down -v

# Перезапустить сервисы
docker-compose restart

# Перезапустить конкретный сервис
docker-compose restart bot
```

## Разработка

### Структура базы данных

**TelegramUser** (telegram_users):
- telegram_id (BIGINT, unique) - Telegram ID пользователя
- username (VARCHAR) - Username в Telegram
- first_name (VARCHAR) - Имя
- last_name (VARCHAR) - Фамилия
- is_receiver (BOOLEAN) - Получатель заявок
- is_active (BOOLEAN) - Активен
- created_at (TIMESTAMP) - Дата регистрации
- updated_at (TIMESTAMP) - Дата обновления

**Application** (applications):
- sender_id (FK) - Отправитель заявки
- vacancy_id (VARCHAR) - ID вакансии
- candidate_full_name (VARCHAR) - ФИО кандидата
- requirements_notes (TEXT) - Соответствие требованиям
- cv_file_name (VARCHAR) - Имя файла CV
- cv_file_path (VARCHAR) - Путь к файлу в MinIO
- cv_file_size (BIGINT) - Размер файла
- cv_mime_type (VARCHAR) - MIME тип файла
- status (VARCHAR) - Статус заявки
- comment (TEXT) - Комментарий
- created_at (TIMESTAMP) - Дата создания
- updated_at (TIMESTAMP) - Дата обновления

### Добавление новых функций

1. Создайте новые модели в `app/core/models/`
2. Создайте миграции: `docker-compose exec app python manage.py makemigrations`
3. Примените миграции: `docker-compose exec app python manage.py migrate`
4. Добавьте API endpoints в `app/core/api/`
5. Зарегистрируйте в Admin: `app/core/admin.py`

## Troubleshooting

### Бот не отвечает

1. Проверьте, что контейнер запущен: `docker-compose ps`
2. Проверьте логи: `docker-compose logs bot`
3. Убедитесь, что указан правильный TELEGRAM_BOT_TOKEN

### Ошибка подключения к БД

1. Проверьте, что PostgreSQL запущен: `docker-compose ps db`
2. Проверьте логи: `docker-compose logs db`
3. Убедитесь, что healthcheck прошел успешно

### MinIO не доступен

1. Проверьте, что MinIO запущен: `docker-compose ps minio`
2. Откройте консоль: http://localhost:9001/
3. Проверьте, что bucket создан

## Лицензия

MIT

## Поддержка

Для вопросов и предложений создавайте Issues в репозитории проекта.
```
