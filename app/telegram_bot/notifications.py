"""Система уведомлений для получателей"""
import logging
from telegram import Bot, InputFile
from telegram.error import TelegramError
import io
import redis

from django.conf import settings
from asgiref.sync import sync_to_async
from core.models import TelegramUser, Application
from core.utils.minio_client import get_minio_client
from core.utils.candidate_matcher import find_existing_candidate

logger = logging.getLogger(__name__)

# Redis клиент для хранения индекса текущего получателя
redis_client = redis.Redis(
    host=settings.REDIS_HOST,
    port=settings.REDIS_PORT,
    db=settings.REDIS_DB,
    decode_responses=True
)

REDIS_KEY_RECEIVER_INDEX = "current_receiver_index"


async def notify_receivers(bot: Bot, application: Application):
    """
    Отправить уведомление получателю с учетом истории кандидата.

    Логика назначения:
    1. Проверяем, не отправлялся ли этот кандидат ранее (по email, телефону, ФИО)
    2. Если да - назначаем того же получателя (вне очереди)
    3. Если нет - используем round-robin для равномерного распределения

    Args:
        bot: Telegram Bot instance
        application: Заявка
    """
    # Получаем всех активных получателей, отсортированных по ID для стабильности
    receivers = await sync_to_async(list)(
        TelegramUser.objects.filter(is_receiver=True, is_active=True).order_by('id')
    )

    if not receivers:
        logger.warning("Нет активных получателей для отправки уведомлений")
        return

    receiver = None
    assignment_reason = "round-robin"  # По умолчанию используем round-robin

    # Шаг 1: Проверяем, отправлялся ли этот кандидат ранее
    existing_application = await sync_to_async(find_existing_candidate)(
        candidate_full_name=application.candidate_full_name,
        candidate_email=application.candidate_email,
        candidate_phone=application.candidate_phone,
        candidate_telegram_username=application.candidate_telegram_username
    )

    if existing_application and existing_application.receiver:
        # Проверяем, что предыдущий получатель все еще активен
        if existing_application.receiver in receivers:
            receiver = existing_application.receiver
            assignment_reason = "existing_candidate"
            logger.info(
                f"Кандидат '{application.candidate_full_name}' уже отправлялся ранее "
                f"(заявка #{existing_application.id}). Назначаем того же получателя: "
                f"{receiver.full_name} (вне очереди)"
            )
        else:
            logger.warning(
                f"Предыдущий получатель кандидата '{application.candidate_full_name}' "
                f"({existing_application.receiver.full_name}) неактивен. Используем round-robin."
            )

    # Шаг 2: Если кандидат новый или предыдущий получатель неактивен - используем round-robin
    if receiver is None:
        # Получаем текущий индекс из Redis
        try:
            current_index = redis_client.get(REDIS_KEY_RECEIVER_INDEX)
            if current_index is None:
                current_index = 0
            else:
                current_index = int(current_index)
        except Exception as e:
            logger.error(f"Ошибка при получении индекса из Redis: {e}")
            current_index = 0

        # Проверяем, что индекс не выходит за границы (на случай если количество получателей изменилось)
        if current_index >= len(receivers):
            current_index = 0

        # Получаем следующего получателя по очереди
        receiver = receivers[current_index]

        # Обновляем индекс для следующей заявки (круговой счетчик)
        next_index = (current_index + 1) % len(receivers)
        try:
            redis_client.set(REDIS_KEY_RECEIVER_INDEX, next_index)
            logger.info(
                f"Round-robin: заявка #{application.id} назначена получателю {receiver.full_name} "
                f"(позиция {current_index + 1}/{len(receivers)}), следующий индекс: {next_index}"
            )
        except Exception as e:
            logger.error(f"Ошибка при сохранении индекса в Redis: {e}")

    # Сохраняем получателя в заявке
    application.receiver = receiver
    await sync_to_async(application.save)(update_fields=['receiver'])

    # Формируем красивое сообщение с эмодзи
    message_parts = [
        "🆕 <b>НОВАЯ ЗАЯВКА НА ВАКАНСИЮ</b>",
        "═" * 40,
        "",
        f"📋 <b>Заявка:</b> #{application.id}",
        f"🔖 <b>ID вакансии:</b> {application.vacancy_id}",
        f"🏢 <b>Компания:</b> {application.company_name}",
        "",
    ]

    # Добавляем пометку если кандидат повторный
    if assignment_reason == "existing_candidate" and existing_application:
        message_parts.extend([
            "🔄 <b>ПОВТОРНАЯ ЗАЯВКА</b>",
            f"   Кандидат уже отправлялся ранее (заявка #{existing_application.id})",
            f"   Предыдущая вакансия: {existing_application.vacancy_id} ({existing_application.company_name})",
            "",
        ])

    message_parts.extend([
        "👤 <b>КАНДИДАТ</b>",
        f"   <b>ФИО:</b> {application.candidate_full_name}",
    ])

    # Показываем исходный текст из шага 7 "как есть"
    if application.candidate_additional_info:
        message_parts.append("")
        message_parts.append("📝 <b>ДОПОЛНИТЕЛЬНАЯ ИНФОРМАЦИЯ:</b>")
        # Добавляем каждую строку с отступом для красоты
        for line in application.candidate_additional_info.split("\n"):
            if line.strip():
                message_parts.append(f"   {line.strip()}")
        message_parts.append("")

    # Показываем распознанные данные (если удалось распарсить)
    parsed_data = []
    if application.candidate_location:
        parsed_data.append(f"   📍 <b>Локация:</b> {application.candidate_location}")

    if application.candidate_birth_date:
        parsed_data.append(
            f"   🎂 <b>Дата рождения:</b> {application.candidate_birth_date.strftime('%d.%m.%Y')}"
        )

    if application.candidate_email:
        parsed_data.append(f"   ✉️ <b>Email:</b> {application.candidate_email}")

    if application.candidate_phone:
        parsed_data.append(f"   📞 <b>Телефон:</b> {application.candidate_phone}")

    if application.candidate_telegram_username:
        parsed_data.append(f"   💬 <b>Telegram:</b> @{application.candidate_telegram_username}")

    if parsed_data:
        message_parts.append("<i>Распознанные данные:</i>")
        message_parts.extend(parsed_data)

    message_parts.extend(
        [
            "",
            f"💰 <b>Рейт:</b> {application.hourly_rate} ₽/час (с НДС)",
            "",
            "📝 <b>СООТВЕТСТВИЕ ТРЕБОВАНИЯМ</b>",
            f"{application.requirements_notes}",
            "",
            "═" * 40,
            f"👨‍💼 <b>Отправитель:</b> {application.sender.full_name}",
            f"📄 <b>CV файл:</b> {application.cv_file_name}",
            f"📦 <b>Размер:</b> {application.cv_file_size / 1024:.1f} KB",
        ]
    )

    message = "\n".join(message_parts)

    # Получаем файл CV из MinIO
    minio_client = get_minio_client()
    logger.info(f"Получение CV файла из MinIO: {application.cv_file_path}")
    success, cv_data, error = minio_client.get_file(application.cv_file_path)

    if not success:
        logger.error(f"Ошибка при получении CV файла из MinIO (путь: {application.cv_file_path}): {error}")
        cv_data = None
    else:
        logger.info(f"CV файл успешно получен из MinIO, размер: {len(cv_data)} байт")

    # Отправляем уведомление выбранному получателю
    try:
        # Отправляем сообщение
        await bot.send_message(
            chat_id=receiver.telegram_id,
            text=message,
            parse_mode="HTML",
        )

        # Отправляем CV файл как документ
        if cv_data:
            try:
                logger.info(f"Отправка CV файла получателю {receiver.telegram_id}, размер: {len(cv_data)} байт")
                await bot.send_document(
                    chat_id=receiver.telegram_id,
                    document=InputFile(io.BytesIO(cv_data), filename=application.cv_file_name),
                    caption=f"📎 CV кандидата: {application.candidate_full_name}",
                )
                logger.info(f"CV файл успешно отправлен получателю {receiver.telegram_id}")
            except TelegramError as e:
                logger.error(f"Ошибка при отправке CV файла получателю {receiver.telegram_id}: {e}", exc_info=True)
                # Если не удалось отправить файл, отправляем ссылку
                await bot.send_message(
                    chat_id=receiver.telegram_id,
                    text=f"⚠️ Не удалось отправить файл. Скачайте CV по ссылке:\n{application.get_cv_download_url()}",
                    parse_mode="HTML",
                )
        else:
            logger.warning(f"CV данные отсутствуют для заявки #{application.id}, отправка файла пропущена")

        logger.info(
            f"Уведомление о заявке #{application.id} успешно отправлено получателю "
            f"{receiver.full_name} (ID: {receiver.telegram_id})"
        )

    except TelegramError as e:
        logger.error(f"Ошибка при отправке уведомления получателю {receiver.telegram_id}: {e}")


async def notify_receiver(bot: Bot, telegram_id: int, message: str):
    """
    Отправить уведомление конкретному получателю

    Args:
        bot: Telegram Bot instance
        telegram_id: Telegram ID получателя
        message: Текст сообщения
    """
    try:
        await bot.send_message(
            chat_id=telegram_id,
            text=message,
            parse_mode="HTML",
        )
        logger.info(f"Уведомление отправлено получателю {telegram_id}")
        return True
    except TelegramError as e:
        logger.error(f"Ошибка при отправке уведомления получателю {telegram_id}: {e}")
        return False
