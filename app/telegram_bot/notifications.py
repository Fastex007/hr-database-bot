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
    Отправить уведомление получателю.
    Если отправитель сам является получателем - назначаем заявку ему.
    Иначе используем round-robin между всеми получателями.

    Args:
        bot: Telegram Bot instance
        application: Заявка
    """
    # Проверяем, является ли отправитель получателем
    sender = application.sender
    if sender.is_receiver and sender.is_active:
        # Отправитель сам является получателем - назначаем заявку ему
        receiver = sender
        logger.info(
            f"Отправитель {sender.full_name} является получателем - "
            f"заявка #{application.id} автоматически назначена ему"
        )
        current_index = None  # Не используем индекс для этого случая
    else:
        # Отправитель не является получателем - используем round-robin
        # Получаем всех активных получателей, отсортированных по ID для стабильности
        receivers = await sync_to_async(list)(
            TelegramUser.objects.filter(is_receiver=True, is_active=True).order_by('id')
        )

        if not receivers:
            logger.warning("Нет активных получателей для отправки уведомлений")
            return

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
        "👤 <b>КАНДИДАТ</b>",
        f"   <b>ФИО:</b> {application.candidate_full_name}",
    ]

    if application.candidate_location:
        message_parts.append(f"   📍 <b>Локация:</b> {application.candidate_location}")

    if application.candidate_birth_date:
        message_parts.append(
            f"   🎂 <b>Дата рождения:</b> {application.candidate_birth_date.strftime('%d.%m.%Y')}"
        )

    if application.candidate_email:
        message_parts.append(f"   ✉️ <b>Email:</b> {application.candidate_email}")

    if application.candidate_phone:
        message_parts.append(f"   📞 <b>Телефон:</b> {application.candidate_phone}")

    if application.candidate_telegram_username:
        message_parts.append(f"   💬 <b>Telegram:</b> @{application.candidate_telegram_username}")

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
    success, cv_data, error = minio_client.get_file(application.cv_file_path)

    if not success:
        logger.error(f"Ошибка при получении CV файла из MinIO: {error}")
        cv_data = None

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
                await bot.send_document(
                    chat_id=receiver.telegram_id,
                    document=InputFile(io.BytesIO(cv_data), filename=application.cv_file_name),
                    caption=f"📎 CV кандидата: {application.candidate_full_name}",
                )
            except TelegramError as e:
                logger.error(f"Ошибка при отправке CV файла получателю {receiver.telegram_id}: {e}")
                # Если не удалось отправить файл, отправляем ссылку
                await bot.send_message(
                    chat_id=receiver.telegram_id,
                    text=f"⚠️ Не удалось отправить файл. Скачайте CV по ссылке:\n{application.get_cv_download_url()}",
                    parse_mode="HTML",
                )

        if current_index is not None:
            # Заявка была назначена через round-robin
            receivers_count = await sync_to_async(
                TelegramUser.objects.filter(is_receiver=True, is_active=True).count
            )()
            logger.info(
                f"Уведомление о заявке #{application.id} отправлено получателю "
                f"{receiver.full_name} (ID: {receiver.telegram_id}) - позиция в очереди: {current_index + 1}/{receivers_count}"
            )
        else:
            # Заявка была назначена отправителю
            logger.info(
                f"Уведомление о заявке #{application.id} отправлено получателю "
                f"{receiver.full_name} (ID: {receiver.telegram_id}) - назначена отправителю"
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
