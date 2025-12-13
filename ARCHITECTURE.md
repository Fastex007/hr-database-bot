# 🏗 Архитектура HR Database Bot

## Общая схема

```
┌─────────────────────────────────────────────────────────────┐
│                      Telegram Users                          │
│                    (Отправители/Получатели)                  │
└──────────────────┬──────────────────────────────────────────┘
                   │
                   ▼
         ┌─────────────────────┐
         │  Telegram Bot API   │
         └─────────┬───────────┘
                   │
                   ▼
    ┌──────────────────────────────────┐
    │      Telegram Bot Service        │
    │  (python-telegram-bot)           │
    │  - Обработка команд              │
    │  - ConversationHandler           │
    │  - Прием файлов                  │
    └──────┬──────────────────┬────────┘
           │                  │
           │                  │ (уведомления)
           ▼                  ▼
    ┌──────────────┐   ┌─────────────────┐
    │   Django     │   │  Notification   │
    │   Models     │   │    Service      │
    └──────┬───────┘   └─────────────────┘
           │
           ▼
    ┌──────────────────────────────────┐
    │       PostgreSQL Database        │
    │  - TelegramUser                  │
    │  - Application                   │
    └──────────────────────────────────┘

    ┌──────────────────────────────────┐
    │          MinIO Storage           │
    │  - CV файлы                      │
    │  - Bucket: hr-cv-files           │
    └──────────────────────────────────┘

    ┌──────────────────────────────────┐
    │       Django Admin Panel         │
    │  - Управление пользователями     │
    │  - Просмотр заявок               │
    │  - Изменение статусов            │
    └──────────────────────────────────┘

    ┌──────────────────────────────────┐
    │         REST API (Ninja)         │
    │  - Скачивание CV                 │
    │  - Доступ к данным               │
    └──────────────────────────────────┘
```

## Компоненты системы

### 1. Telegram Bot Service

**Файл**: `app/telegram_bot/bot.py`

**Назначение**: Основной сервис для взаимодействия с пользователями через Telegram

**Функции**:
- Регистрация пользователей (`/start`)
- Сбор данных заявки через ConversationHandler (`/new_application`)
- Обработка документов (CV файлы)
- Валидация данных
- Отмена операций (`/cancel`)

**Состояния разговора**:
1. `VACANCY_ID` - Ввод ID вакансии
2. `CANDIDATE_NAME` - Ввод ФИО кандидата
3. `REQUIREMENTS` - Ввод соответствия требованиям
4. `CV_FILE` - Загрузка CV файла

### 2. Notification Service

**Файл**: `app/telegram_bot/notifications.py`

**Назначение**: Отправка уведомлений получателям

**Функции**:
- `notify_receivers()` - Отправка уведомлений всем активным получателям
- `notify_receiver()` - Отправка уведомления конкретному пользователю

**Формат уведомления**:
```
🆕 Новая заявка на вакансию!

Заявка: #123
ID вакансии: VAC-001
Кандидат: Иванов Иван Иванович
Отправитель: @username

Соответствие требованиям:
[текст комментария]

CV файл: resume.docx
Размер: 45.2 KB

Скачать CV: [ссылка]
```

### 3. MinIO Client

**Файл**: `app/core/utils/minio_client.py`

**Назначение**: Взаимодействие с MinIO для хранения файлов

**Функции**:
- `upload_file()` - Загрузка файла в MinIO
- `get_file()` - Получение файла из MinIO
- `get_presigned_url()` - Генерация временной ссылки для скачивания
- `delete_file()` - Удаление файла

**Структура хранения**:
```
hr-cv-files/
└── cv/
    └── {timestamp}_{uuid}_{original_filename}

Пример: cv/20250104_143022_a1b2c3d4_resume.docx
```

### 4. Django Models

#### TelegramUser

**Файл**: `app/core/models/user.py`

**Поля**:
- `telegram_id` - Уникальный ID пользователя в Telegram
- `username` - Username в Telegram
- `first_name`, `last_name` - Имя и фамилия
- `is_receiver` - Флаг получателя заявок
- `is_active` - Активен ли пользователь
- `created_at`, `updated_at` - Временные метки

**Методы**:
- `full_name` - Полное имя пользователя
- `__str__()` - Строковое представление

#### Application

**Файл**: `app/core/models/application.py`

**Поля**:
- `sender` - FK на TelegramUser (отправитель)
- `vacancy_id` - ID вакансии
- `candidate_full_name` - ФИО кандидата
- `requirements_notes` - Комментарий о требованиях
- `cv_file_name`, `cv_file_path`, `cv_file_size`, `cv_mime_type` - Данные CV файла
- `status` - Статус заявки (new, in_review, accepted, rejected)
- `comment` - Комментарий к заявке
- `created_at`, `updated_at` - Временные метки

**Методы**:
- `get_cv_download_url()` - Получить URL для скачивания CV

### 5. REST API

**Файл**: `app/core/api/applications.py`

**Endpoints**:
- `GET /api/applications/{id}/download-cv/` - Скачивание CV файла

### 6. Django Admin

**Файл**: `app/core/admin.py`

**Возможности**:
- Просмотр и управление пользователями Telegram
- Просмотр всех заявок
- Изменение статуса заявок
- Добавление комментариев
- Скачивание CV файлов
- Цветовая индикация статусов

## Поток данных

### Создание заявки

```
1. Пользователь → /new_application → Telegram Bot
2. Telegram Bot → Запрашивает ID вакансии
3. Пользователь → Вводит данные (4 шага)
4. Telegram Bot → Скачивает CV файл
5. Telegram Bot → MinIO Client → Загрузка файла в MinIO
6. Telegram Bot → Django ORM → Создание Application
7. Telegram Bot → Notification Service
8. Notification Service → Telegram Bot API → Уведомления получателям
```

### Скачивание CV

```
1. Получатель → Клик на ссылку
2. Django API → get_minio_client()
3. MinIO Client → Получение файла из MinIO
4. Django API → HttpResponse с файлом
5. Браузер → Скачивание файла
```

## Безопасность

### Текущая реализация

- Нет аутентификации API endpoints (CV может скачать любой)
- Нет rate limiting на создание заявок
- Нет проверки размера файлов

### Рекомендации для продакшена

1. **API Authentication**:
   ```python
   from ninja.security import HttpBearer

   class AuthBearer(HttpBearer):
       def authenticate(self, request, token):
           # Проверка токена
           pass
   ```

2. **Rate Limiting**:
   - Использовать django-ratelimit или Redis-based rate limiting
   - Ограничить количество заявок от одного пользователя

3. **Файлы**:
   - Проверка MIME типа файла
   - Ограничение размера файла (например, 10MB)
   - Сканирование файлов на вирусы

4. **Валидация**:
   - Проверка формата ID вакансии
   - Валидация ФИО (запрет спецсимволов)
   - Санитизация комментариев

## Масштабирование

### Для большой нагрузки

1. **Telegram Bot**:
   - Использовать webhook вместо polling
   - Запустить несколько инстансов бота

2. **Обработка файлов**:
   - Асинхронная загрузка в MinIO через Huey
   - Конвертация Word → PDF для предпросмотра

3. **База данных**:
   - Настроить индексы (уже добавлены)
   - Connection pooling
   - Read replicas для аналитики

4. **MinIO**:
   - Distributed MinIO setup
   - CDN для раздачи файлов

## Мониторинг

### Рекомендуемые метрики

- Количество заявок за период
- Время обработки заявки
- Размер хранилища MinIO
- Ошибки при отправке уведомлений
- Uptime бота

### Логирование

Все компоненты используют стандартный Python logging:
- `telegram_bot.bot` - Действия бота
- `telegram_bot.notifications` - Уведомления
- `core.utils.minio_client` - Операции с файлами

## Разработка

### Добавление новых полей в заявку

1. Добавить поле в модель `Application`
2. Создать миграцию: `python manage.py makemigrations`
3. Применить миграцию: `python manage.py migrate`
4. Добавить обработку в бот (новый state в ConversationHandler)
5. Обновить уведомление в `notifications.py`
6. Добавить в Django Admin

### Добавление новых команд бота

```python
async def my_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Hello!")

# В main()
application.add_handler(CommandHandler("mycommand", my_command))
```

### Добавление API endpoints

```python
# В app/core/api/my_router.py
from ninja import Router

router = Router()

@router.get("/my-endpoint/")
def my_endpoint(request):
    return {"status": "ok"}

# В config/urls.py
from core.api.my_router import router as my_router
api.add_router("", my_router)
```
