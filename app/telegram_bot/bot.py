"""Telegram бот для приема заявок"""
import logging
import os
import sys
import django

# Настройка Django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
    ]
)

from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ConversationHandler,
    filters,
    ContextTypes,
)
from django.conf import settings
from asgiref.sync import sync_to_async

from core.models import TelegramUser, Application as ApplicationModel
from core.utils.minio_client import get_minio_client
from core.utils.google_sheets import get_google_sheets_client
from .notifications import notify_receivers

logger = logging.getLogger(__name__)

# Состояния разговора
(
    VACANCY_ID,
    COMPANY_NAME,
    CANDIDATE_NAME,
    CV_FILE,
    HOURLY_RATE,
    REQUIREMENTS,
    ADDITIONAL_INFO,
) = range(7)

# Клавиатуры
def get_main_keyboard():
    """Главная клавиатура с основными командами"""
    keyboard = [
        ["📝 Создать заявку"],
        ["ℹ️ Помощь", "❌ Отмена"],
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)


def get_cancel_keyboard():
    """Клавиатура только с кнопкой отмены"""
    keyboard = [["❌ Отмена"]]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обработчик команды /start"""
    user = update.effective_user
    telegram_id = user.id

    logger.info(f"Команда /start от пользователя {user.username or user.first_name} (ID: {telegram_id})")

    # Создаем или получаем пользователя
    telegram_user, created = await sync_to_async(TelegramUser.objects.get_or_create)(
        telegram_id=telegram_id,
        defaults={
            "username": user.username,
            "first_name": user.first_name,
            "last_name": user.last_name,
        },
    )

    if not created:
        # Обновляем данные пользователя
        telegram_user.username = user.username
        telegram_user.first_name = user.first_name
        telegram_user.last_name = user.last_name
        await sync_to_async(telegram_user.save)()
        logger.info(f"Пользователь {telegram_user.full_name} (ID: {telegram_id}) обновлен")
    else:
        logger.info(f"Создан новый пользователь {telegram_user.full_name} (ID: {telegram_id})")

    welcome_text = (
        f"Привет, {telegram_user.full_name}!\n\n"
        "Это бот для отправки заявок на вакансии.\n\n"
    )

    if telegram_user.is_receiver:
        welcome_text += (
            "Вы являетесь <b>получателем заявок</b>. "
            "Вам будут приходить уведомления о новых заявках.\n\n"
        )

    welcome_text += (
        "Чтобы отправить заявку, нажмите кнопку 📝 <b>Создать заявку</b> или используйте команду /new_application\n"
        "Для отмены операции нажмите ❌ <b>Отмена</b> или используйте /cancel"
    )

    await update.message.reply_text(welcome_text, parse_mode="HTML", reply_markup=get_main_keyboard())
    return ConversationHandler.END


async def new_application(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Начать процесс создания новой заявки"""
    user = update.effective_user
    logger.info(f"Пользователь {user.username or user.first_name} (ID: {user.id}) начал создание заявки")

    await update.message.reply_text(
        "Начинаем процесс создания заявки.\n\n"
        "<b>Шаг 1/7:</b> Пожалуйста, укажите <b>ID вакансии (только номер)</b>",
        parse_mode="HTML",
        reply_markup=get_cancel_keyboard(),
    )
    return VACANCY_ID


async def vacancy_id_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обработка ID вакансии"""
    vacancy_id = update.message.text.strip()

    logger.info(f"Получен ID вакансии: {vacancy_id} от пользователя ID: {update.effective_user.id}")

    if not vacancy_id:
        await update.message.reply_text(
            "❌ ID вакансии не может быть пустым. Пожалуйста, укажите ID вакансии (только номер):",
            parse_mode="HTML",
        )
        return VACANCY_ID

    # Убираем пробелы из введенного значения
    vacancy_id_clean = vacancy_id.replace(" ", "")

    # Проверяем, что это число
    if not vacancy_id_clean.isdigit():
        await update.message.reply_text(
            "❌ ID вакансии должен содержать только цифры. Пожалуйста, укажите корректное число в качестве ID вакансии:",
            parse_mode="HTML",
        )
        return VACANCY_ID

    context.user_data["vacancy_id"] = vacancy_id_clean
    await update.message.reply_text(
        "<b>Шаг 2/7:</b> Введите <b>наименование вашей компании</b>",
        parse_mode="HTML",
        reply_markup=get_cancel_keyboard(),
    )
    return COMPANY_NAME


async def company_name_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обработка наименования компании"""
    company_name = update.message.text.strip()

    if not company_name:
        await update.message.reply_text(
            "❌ Наименование компании не может быть пустым. Пожалуйста, введите название:",
            parse_mode="HTML",
        )
        return COMPANY_NAME

    context.user_data["company_name"] = company_name
    await update.message.reply_text(
        "<b>Шаг 3/7:</b> Пожалуйста, введите <b>ФИО кандидата</b>",
        parse_mode="HTML",
        reply_markup=get_cancel_keyboard(),
    )
    return CANDIDATE_NAME


async def candidate_name_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обработка ФИО кандидата"""
    candidate_name = update.message.text.strip()

    if not candidate_name:
        await update.message.reply_text(
            "❌ ФИО кандидата не может быть пустым. Пожалуйста, введите ФИО:",
            parse_mode="HTML",
        )
        return CANDIDATE_NAME

    context.user_data["candidate_name"] = candidate_name
    await update.message.reply_text(
        "<b>Шаг 4/7:</b> Загрузите <b>файл CV в формате Word</b> (документ .doc или .docx)",
        parse_mode="HTML",
        reply_markup=get_cancel_keyboard(),
    )
    return CV_FILE


async def hourly_rate_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обработка рейта в час"""
    rate_text = update.message.text.strip()

    # Валидация: проверяем что это число
    try:
        # Убираем возможные пробелы и запятые
        rate_text = rate_text.replace(" ", "").replace(",", ".")
        hourly_rate = float(rate_text)

        if hourly_rate <= 0:
            await update.message.reply_text(
                "❌ Рейт должен быть положительным числом. Пожалуйста, введите корректное значение:",
                parse_mode="HTML",
            )
            return HOURLY_RATE

        context.user_data["hourly_rate"] = hourly_rate
        await update.message.reply_text(
            "<b>Шаг 6/7:</b> Пришлите <b>заполненную оценку по требованиям</b> (+/-)\n\n"
            "Укажите насколько кандидат соответствует требованиям вакансии",
            parse_mode="HTML",
            reply_markup=get_cancel_keyboard(),
        )
        return REQUIREMENTS

    except ValueError:
        await update.message.reply_text(
            "❌ Некорректный формат числа. Пожалуйста, введите рейт в час (например: 5000 или 5000.50):",
            parse_mode="HTML",
            reply_markup=get_cancel_keyboard(),
        )
        return HOURLY_RATE


async def requirements_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обработка соответствия требованиям"""
    requirements = update.message.text.strip()

    if not requirements:
        await update.message.reply_text(
            "❌ Оценка по требованиям не может быть пустой. Пожалуйста, укажите соответствие:",
            parse_mode="HTML",
        )
        return REQUIREMENTS

    context.user_data["requirements"] = requirements
    await update.message.reply_text(
        "<b>Шаг 7/7:</b> Укажите, пожалуйста, следующие данные по специалисту:\n\n"
        "• <b>Локация:</b> (город, страна)\n"
        "• <b>Дата рождения:</b> (в формате ДД.ММ.ГГГГ)\n"
        "• <b>Личная почта:</b> (если указано в требованиях к вакансии)\n"
        "• <b>Личный телефон:</b> (если указано в требованиях к вакансии)\n"
        "• <b>Telegram username:</b> (если ваши настройки приватности не позволяют нам увидеть его)\n\n"
        "<i>Если какая-то информация не требуется или неизвестна, укажите \"-\" или пропустите её.</i>\n\n"
        "Пример:\n"
        "Локация: Москва, Россия\n"
        "Дата рождения: 15.03.1990\n"
        "Почта: example@mail.com\n"
        "Телефон: +7 999 123-45-67\n"
        "Telegram: @username",
        parse_mode="HTML",
        reply_markup=get_cancel_keyboard(),
    )
    return ADDITIONAL_INFO


async def cv_file_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обработка CV файла"""
    user = update.effective_user

    # Проверяем, что это именно файл (документ)
    if not update.message.document:
        await update.message.reply_text(
            "❌ <b>Это не файл!</b>\n\n"
            "Пожалуйста, отправьте файл CV как <b>документ</b> (не как фото или другой тип сообщения).\n\n"
            "Чтобы отправить документ:\n"
            "1. Нажмите на 📎 (скрепку) в Telegram\n"
            "2. Выберите 'Файл' или 'Документ'\n"
            "3. Выберите файл CV в формате .doc или .docx",
            parse_mode="HTML",
            reply_markup=get_cancel_keyboard(),
        )
        logger.warning(f"Пользователь ID: {user.id} отправил не документ на шаге загрузки CV")
        return CV_FILE

    document = update.message.document

    # Проверяем размер файла (макс 20 МБ)
    if document.file_size > 20 * 1024 * 1024:
        await update.message.reply_text(
            "❌ <b>Размер файла слишком большой!</b>\n\n"
            f"📦 Размер вашего файла: {document.file_size / 1024 / 1024:.1f} МБ\n"
            f"📏 Максимальный размер: 20 МБ\n\n"
            "Пожалуйста, отправьте файл меньшего размера.",
            parse_mode="HTML",
            reply_markup=get_cancel_keyboard(),
        )
        logger.warning(
            f"Пользователь ID: {user.id} отправил слишком большой файл: "
            f"{document.file_size / 1024 / 1024:.1f} МБ"
        )
        return CV_FILE

    # Проверяем тип файла
    is_word_file = False
    if document.file_name:
        is_word_file = document.file_name.lower().endswith((".doc", ".docx"))

    if document.mime_type:
        is_word_file = is_word_file or any(
            word_type in document.mime_type.lower()
            for word_type in ["word", "document", "msword", "officedocument"]
        )

    if not is_word_file:
        file_ext = document.file_name.split(".")[-1] if document.file_name and "." in document.file_name else "неизвестно"
        await update.message.reply_text(
            "❌ <b>Неправильный формат файла!</b>\n\n"
            f"📄 Вы отправили: <code>{document.file_name or 'файл без имени'}</code>\n"
            f"📝 Расширение: <code>.{file_ext}</code>\n\n"
            "✅ <b>Нужен файл в формате:</b> .doc или .docx (Microsoft Word)\n\n"
            "Пожалуйста, отправьте CV в правильном формате.",
            parse_mode="HTML",
            reply_markup=get_cancel_keyboard(),
        )
        logger.warning(
            f"Пользователь ID: {user.id} отправил файл неправильного формата: "
            f"{document.file_name}, mime_type: {document.mime_type}"
        )
        return CV_FILE

    await update.message.reply_text("⏳ Загружаю файл, пожалуйста подождите...")

    logger.info(
        f"Загрузка CV файла от пользователя ID: {user.id}, "
        f"имя файла: {document.file_name}, размер: {document.file_size / 1024:.1f} KB"
    )

    try:
        # Скачиваем файл
        file = await context.bot.get_file(document.file_id)
        file_data = await file.download_as_bytearray()

        # Сохраняем информацию о файле
        context.user_data["cv_file_id"] = document.file_id
        context.user_data["cv_file_data"] = bytes(file_data)
        context.user_data["cv_file_name"] = document.file_name
        context.user_data["cv_file_size"] = document.file_size
        context.user_data["cv_mime_type"] = (
            document.mime_type or "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )

        logger.info(f"CV файл успешно загружен от пользователя ID: {user.id}")

        await update.message.reply_text(
            "✅ Файл получен!\n\n"
            "<b>Шаг 5/7:</b> Введите <b>рейт в час в рублях</b> (с учетом НДС)\n\n"
            "Пример: 5000 или 5000.50",
            parse_mode="HTML",
            reply_markup=get_cancel_keyboard(),
        )
        return HOURLY_RATE

    except Exception as e:
        logger.error(f"Ошибка при загрузке файла от пользователя ID: {user.id}: {e}", exc_info=True)
        await update.message.reply_text(
            "❌ <b>Произошла ошибка при загрузке файла</b>\n\n"
            f"Детали ошибки: <code>{str(e)}</code>\n\n"
            "Пожалуйста, попробуйте еще раз или обратитесь к администратору.",
            parse_mode="HTML",
            reply_markup=get_cancel_keyboard(),
        )
        return CV_FILE


async def additional_info_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обработка дополнительной информации и создание заявки"""
    user = update.effective_user

    # Проверяем что пришло текстовое сообщение
    if not update.message or not update.message.text:
        await update.message.reply_text(
            "❌ Пожалуйста, отправьте текстовое сообщение с дополнительной информацией о кандидате.",
            reply_markup=get_cancel_keyboard()
        )
        return ADDITIONAL_INFO

    additional_info_text = update.message.text.strip()

    logger.info(f"Начало создания заявки для пользователя ID: {user.id}")

    # Парсим дополнительную информацию
    from datetime import datetime
    import re

    location = ""
    birth_date = None
    email = ""
    phone = ""
    telegram_username = ""

    lines = additional_info_text.split("\n")
    for line in lines:
        line = line.strip()
        if not line or line == "-":
            continue

        # Убираем маркеры списка (•, -, *, число с точкой) в начале строки
        line = re.sub(r"^[•\-\*]\s*", "", line).strip()
        line = re.sub(r"^\d+\.\s*", "", line).strip()

        # Парсим локацию
        if re.match(r"^(локация|location|город|city)[\s:.]+", line, re.IGNORECASE):
            location = re.sub(r"^(локация|location|город|city)[\s:.]+", "", line, flags=re.IGNORECASE).strip()
        elif not location and "," in line and not "@" in line and not re.match(r"\d{1,2}\.\d{1,2}\.\d{4}", line):
            # Если строка содержит запятую и не содержит @, скорее всего это локация
            location = line

        # Парсим дату рождения
        if re.match(r"^(дата[\s_]рождения|date[\s_]of[\s_]birth|birth[\s_]date|др)[\s:.]+", line, re.IGNORECASE):
            date_str = re.sub(
                r"^(дата[\s_]рождения|date[\s_]of[\s_]birth|birth[\s_]date|др)[\s:.]+", "", line, flags=re.IGNORECASE
            ).strip()
            try:
                birth_date = datetime.strptime(date_str, "%d.%m.%Y").date()
            except ValueError:
                pass
        elif not birth_date and re.match(r"^\d{1,2}\.\d{1,2}\.\d{4}$", line):
            # Если строка соответствует формату даты
            try:
                birth_date = datetime.strptime(line, "%d.%m.%Y").date()
            except ValueError:
                pass

        # Парсим email - сначала с префиксом
        if re.match(r"^(почта|email|e-mail|mail|личная[\s_]почта)[\s:.]+", line, re.IGNORECASE):
            email_text = re.sub(r"^(почта|email|e-mail|mail|личная[\s_]почта)[\s:.]+", "", line, flags=re.IGNORECASE).strip()
            # Извлекаем только email, если есть дополнительный текст
            email_match = re.search(r'[\w\.-]+@[\w\.-]+\.\w+', email_text)
            if email_match:
                email = email_match.group(0)
            else:
                email = email_text
        elif not email and "@" in line and not line.startswith("@"):
            # Если строка содержит @, извлекаем email
            email_match = re.search(r'[\w\.-]+@[\w\.-]+\.\w+', line)
            if email_match:
                email = email_match.group(0)

        # Парсим телефон - поддерживаем "Тел.", "Тел:", "Телефон:" и т.д.
        if re.match(r"^(телефон|phone|тел|tel|личный[\s_]телефон)[\s:.]+", line, re.IGNORECASE):
            phone_text = re.sub(r"^(телефон|phone|тел|tel|личный[\s_]телефон)[\s:.]+", "", line, flags=re.IGNORECASE).strip()
            # Извлекаем телефон, убирая возможные пометки типа (A1), (МТС) и т.д.
            phone_match = re.search(r'[\+]?[\d\s\-\(\)]{10,}', phone_text)
            if phone_match:
                phone = phone_match.group(0).strip()
            else:
                phone = phone_text
        elif not phone and re.match(r"^[\+]?[\d\s\-\(\)]+$", line) and len(re.sub(r"[\s\-\(\)]", "", line)) >= 10:
            # Если строка содержит только цифры и спецсимволы телефона
            phone = line

        # Парсим telegram username
        if re.match(r"^(telegram|телеграм|username|юзернейм)[\s:.]+", line, re.IGNORECASE):
            telegram_username = re.sub(
                r"^(telegram|телеграм|username|юзернейм)[\s:.]+", "", line, flags=re.IGNORECASE
            ).strip()
            if telegram_username.startswith("@"):
                telegram_username = telegram_username[1:]
        elif not telegram_username and line.startswith("@"):
            telegram_username = line[1:]

    await update.message.reply_text("⏳ Создаю заявку, пожалуйста подождите...")

    try:
        # Загружаем файл в MinIO
        logger.info(f"Загрузка CV в MinIO для пользователя ID: {user.id}")
        minio_client = get_minio_client()
        success, file_path, error = minio_client.upload_file(
            context.user_data["cv_file_data"],
            context.user_data["cv_file_name"],
            context.user_data["cv_mime_type"],
        )

        if not success:
            logger.error(f"Ошибка загрузки CV в MinIO для пользователя ID: {user.id}: {error}")
            await update.message.reply_text(
                f"❌ Ошибка при загрузке файла в хранилище: {error}\n\n"
                "Попробуйте еще раз или обратитесь к администратору."
            )
            return ConversationHandler.END

        # Получаем или создаем пользователя
        telegram_user, created = await sync_to_async(TelegramUser.objects.get_or_create)(
            telegram_id=update.effective_user.id,
            defaults={
                "username": update.effective_user.username,
                "first_name": update.effective_user.first_name,
                "last_name": update.effective_user.last_name,
            },
        )
        if created:
            logger.warning(
                f"Пользователь {update.effective_user.id} не был найден в базе и был создан автоматически. "
                f"Username: {update.effective_user.username}, "
                f"Имя: {update.effective_user.first_name} {update.effective_user.last_name}"
            )

        # Создаем заявку
        application = await sync_to_async(ApplicationModel.objects.create)(
            sender=telegram_user,
            vacancy_id=context.user_data["vacancy_id"],
            company_name=context.user_data["company_name"],
            candidate_full_name=context.user_data["candidate_name"],
            hourly_rate=context.user_data["hourly_rate"],
            requirements_notes=context.user_data["requirements"],
            cv_file_name=context.user_data["cv_file_name"],
            cv_file_path=file_path,
            cv_file_size=context.user_data["cv_file_size"],
            cv_mime_type=context.user_data["cv_mime_type"],
            candidate_additional_info=additional_info_text,  # Сохраняем исходный текст
            candidate_location=location,
            candidate_birth_date=birth_date,
            candidate_email=email,
            candidate_phone=phone,
            candidate_telegram_username=telegram_username,
        )

        logger.info(
            f"✅ Заявка #{application.id} успешно создана! "
            f"Вакансия: {application.vacancy_id}, Компания: {application.company_name}, "
            f"Кандидат: {application.candidate_full_name}, Отправитель ID: {user.id}"
        )

        # Формируем сообщение об успехе
        success_message = (
            f"✅ <b>Заявка #{application.id} успешно создана!</b>\n\n"
            f"📋 <b>ID вакансии:</b> {application.vacancy_id}\n"
            f"🏢 <b>Компания:</b> {application.company_name}\n"
            f"👤 <b>Кандидат:</b> {application.candidate_full_name}\n"
            f"💰 <b>Рейт:</b> {application.hourly_rate} ₽/час\n"
        )

        if location:
            success_message += f"📍 <b>Локация:</b> {location}\n"
        if birth_date:
            success_message += f"🎂 <b>Дата рождения:</b> {birth_date.strftime('%d.%m.%Y')}\n"

        success_message += "\n🔔 Менеджер WMT уже уведомлен о новом кандидате."

        await update.message.reply_text(success_message, parse_mode="HTML", reply_markup=get_main_keyboard())

        # Сначала назначаем ответственного (receiver) через notify_receivers
        logger.info(f"Отправка уведомлений о заявке #{application.id}")
        await notify_receivers(context.bot, application)

        # Потом сохраняем в Google Sheets (после того как receiver уже назначен)
        try:
            logger.info(f"Сохранение заявки #{application.id} в Google Sheets")
            google_sheets_client = get_google_sheets_client()
            google_sheets_client.add_application(application)
            logger.info(f"Заявка #{application.id} успешно сохранена в Google Sheets")
        except Exception as e:
            logger.error(f"Ошибка при сохранении заявки #{application.id} в Google Sheets: {e}", exc_info=True)
            # Не прерываем работу бота если Google Sheets недоступен

        # Очищаем данные пользователя
        context.user_data.clear()

        return ConversationHandler.END

    except Exception as e:
        logger.error(f"Ошибка при создании заявки: {e}", exc_info=True)
        await update.message.reply_text(
            f"❌ Произошла ошибка при создании заявки: {e}\n\n"
            "Попробуйте еще раз или обратитесь к администратору.",
            reply_markup=get_main_keyboard(),
        )
        context.user_data.clear()
        return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Отмена операции"""
    user = update.effective_user
    logger.info(f"Пользователь {user.username or user.first_name} (ID: {user.id}) отменил операцию")

    context.user_data.clear()
    await update.message.reply_text(
        "❌ Операция отменена.", reply_markup=get_main_keyboard()
    )
    return ConversationHandler.END


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обработчик команды помощи"""
    user = update.effective_user
    logger.info(f"Команда /help от пользователя {user.username or user.first_name} (ID: {user.id})")

    help_text = (
        "ℹ️ <b>СПРАВКА ПО БОТУ</b>\n\n"
        "<b>Доступные команды:</b>\n"
        "📝 <b>Создать заявку</b> - начать процесс создания новой заявки на вакансию\n"
        "ℹ️ <b>Помощь</b> - показать это сообщение\n"
        "❌ <b>Отмена</b> - отменить текущую операцию\n\n"
        "<b>Как создать заявку:</b>\n"
        "1. Нажмите кнопку 📝 <b>Создать заявку</b>\n"
        "2. Следуйте инструкциям бота (7 шагов)\n"
        "3. Укажите все необходимые данные\n"
        "4. Загрузите CV в формате Word (.doc/.docx)\n"
        "5. Заявка будет автоматически отправлена получателю\n\n"
        "<b>Требования к CV:</b>\n"
        "• Формат: Microsoft Word (.doc или .docx)\n"
        "• Максимальный размер: 20 МБ\n"
        "• Файл должен быть отправлен как документ\n\n"
        "По вопросам работы бота обращайтесь к администратору."
    )

    await update.message.reply_text(help_text, parse_mode="HTML", reply_markup=get_main_keyboard())
    return ConversationHandler.END


async def handle_text_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обработчик текстовых кнопок"""
    text = update.message.text
    user = update.effective_user

    if text == "📝 Создать заявку":
        return await new_application(update, context)
    elif text == "ℹ️ Помощь":
        return await help_command(update, context)
    elif text == "❌ Отмена":
        return await cancel(update, context)
    else:
        # Неизвестная команда
        await update.message.reply_text(
            "❓ Неизвестная команда. Используйте кнопки меню или команды:\n"
            "/start - начать работу\n"
            "/new_application - создать заявку\n"
            "/help - справка\n"
            "/cancel - отмена",
            reply_markup=get_main_keyboard(),
        )
        return ConversationHandler.END


def main():
    """Запуск бота"""
    logger.info("=" * 60)
    logger.info("🤖 Запуск Telegram бота для приема заявок на вакансии")
    logger.info("=" * 60)

    if not settings.TELEGRAM_BOT_TOKEN:
        logger.error("❌ TELEGRAM_BOT_TOKEN не указан в настройках!")
        return

    logger.info(f"✅ Токен бота загружен: {settings.TELEGRAM_BOT_TOKEN[:10]}...")
    logger.info(f"📊 Домен: {settings.DOMAIN}")
    logger.info(f"🗄️  База данных: {settings.DATABASES['default']['NAME']} @ {settings.DATABASES['default']['HOST']}")
    logger.info(f"📦 MinIO: {settings.MINIO_ENDPOINT}")
    logger.info(f"💾 Redis: {settings.REDIS_HOST}:{settings.REDIS_PORT}")

    # Создаем приложение
    logger.info("Создание экземпляра Telegram Application...")
    application = Application.builder().token(settings.TELEGRAM_BOT_TOKEN).build()

    # Обработчик разговора для создания заявки
    conv_handler = ConversationHandler(
        entry_points=[
            CommandHandler("new_application", new_application),
            MessageHandler(filters.Regex("^📝 Создать заявку$"), new_application),
        ],
        states={
            VACANCY_ID: [
                MessageHandler(filters.Regex("^❌ Отмена$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, vacancy_id_handler),
            ],
            COMPANY_NAME: [
                MessageHandler(filters.Regex("^❌ Отмена$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, company_name_handler),
            ],
            CANDIDATE_NAME: [
                MessageHandler(filters.Regex("^❌ Отмена$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, candidate_name_handler),
            ],
            CV_FILE: [
                MessageHandler(filters.Regex("^❌ Отмена$"), cancel),
                MessageHandler(filters.Document.ALL | filters.ALL, cv_file_handler),
            ],
            HOURLY_RATE: [
                MessageHandler(filters.Regex("^❌ Отмена$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, hourly_rate_handler),
            ],
            REQUIREMENTS: [
                MessageHandler(filters.Regex("^❌ Отмена$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, requirements_handler),
            ],
            ADDITIONAL_INFO: [
                MessageHandler(filters.Regex("^❌ Отмена$"), cancel),
                MessageHandler(filters.TEXT & ~filters.COMMAND, additional_info_handler),
            ],
        },
        fallbacks=[
            CommandHandler("cancel", cancel),
            MessageHandler(filters.Regex("^❌ Отмена$"), cancel),
        ],
    )

    # Регистрируем обработчики
    logger.info("Регистрация обработчиков команд...")
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(conv_handler)
    # Обработчик кнопок вне разговора
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_buttons))
    logger.info("✅ Обработчики зарегистрированы")

    # Запускаем бота
    logger.info("=" * 60)
    logger.info("🚀 БОТ УСПЕШНО ЗАПУЩЕН И ГОТОВ К РАБОТЕ!")
    logger.info("=" * 60)
    logger.info("Ожидание обновлений от Telegram...")

    try:
        application.run_polling(allowed_updates=Update.ALL_TYPES)
    except KeyboardInterrupt:
        logger.info("⏹️  Получен сигнал остановки (Ctrl+C)")
    except Exception as e:
        logger.error(f"❌ Критическая ошибка при работе бота: {e}", exc_info=True)
    finally:
        logger.info("👋 Бот остановлен")


if __name__ == "__main__":
    main()
