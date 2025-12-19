"""Утилита для поиска и сопоставления кандидатов"""
import re
import logging
from typing import Optional
from difflib import SequenceMatcher

from core.models import Application

logger = logging.getLogger(__name__)


def normalize_name(name: str) -> str:
    """
    Нормализация ФИО для сравнения

    Args:
        name: ФИО кандидата

    Returns:
        str: Нормализованное ФИО (нижний регистр, без лишних пробелов)
    """
    if not name:
        return ""

    # Приводим к нижнему регистру
    name = name.lower().strip()

    # Убираем множественные пробелы
    name = re.sub(r'\s+', ' ', name)

    # Убираем точки (для инициалов)
    name = name.replace('.', '')

    return name


def normalize_phone(phone: str) -> str:
    """
    Нормализация телефона для сравнения

    Args:
        phone: Номер телефона

    Returns:
        str: Только цифры
    """
    if not phone:
        return ""

    # Оставляем только цифры
    digits = re.sub(r'\D', '', phone)

    # Убираем ведущую 8 или 7 для российских номеров (приводим к единому формату)
    if digits.startswith('8') and len(digits) == 11:
        digits = '7' + digits[1:]

    return digits


def normalize_email(email: str) -> str:
    """
    Нормализация email для сравнения

    Args:
        email: Email адрес

    Returns:
        str: Нормализованный email (нижний регистр, без пробелов)
    """
    if not email:
        return ""

    return email.lower().strip()


def normalize_telegram_username(username: str) -> str:
    """
    Нормализация telegram username для сравнения

    Args:
        username: Telegram username

    Returns:
        str: Нормализованный username (нижний регистр, без @)
    """
    if not username:
        return ""

    username = username.lower().strip()
    if username.startswith('@'):
        username = username[1:]

    return username


def calculate_similarity(str1: str, str2: str) -> float:
    """
    Вычислить сходство двух строк (0.0 - 1.0)

    Args:
        str1: Первая строка
        str2: Вторая строка

    Returns:
        float: Коэффициент сходства от 0.0 до 1.0
    """
    if not str1 or not str2:
        return 0.0

    return SequenceMatcher(None, str1, str2).ratio()


def find_existing_candidate(
    candidate_full_name: str,
    candidate_email: str = "",
    candidate_phone: str = "",
    candidate_telegram_username: str = "",
    name_similarity_threshold: float = 0.85
) -> Optional[Application]:
    """
    Найти существующую заявку того же кандидата

    Алгоритм:
    1. Точное совпадение по email (если указан) - 100% уверенность
    2. Точное совпадение по телефону (если указан) - 100% уверенность
    3. Точное совпадение по telegram username (если указан) - 100% уверенность
    4. Fuzzy matching по ФИО (>85% сходства) - высокая уверенность

    Args:
        candidate_full_name: ФИО кандидата
        candidate_email: Email кандидата (опционально)
        candidate_phone: Телефон кандидата (опционально)
        candidate_telegram_username: Telegram username (опционально)
        name_similarity_threshold: Порог сходства для ФИО (по умолчанию 0.85)

    Returns:
        Optional[Application]: Предыдущая заявка того же кандидата или None
    """

    # Нормализуем входные данные
    norm_email = normalize_email(candidate_email)
    norm_phone = normalize_phone(candidate_phone)
    norm_telegram = normalize_telegram_username(candidate_telegram_username)
    norm_name = normalize_name(candidate_full_name)

    # 1. Поиск по точному совпадению email (самый надежный способ)
    if norm_email:
        email_matches = Application.objects.filter(
            candidate_email__iexact=norm_email,
            receiver__isnull=False  # Только заявки с назначенным получателем
        ).order_by('created_at').first()

        if email_matches:
            logger.info(
                f"Найден кандидат по email '{norm_email}': "
                f"заявка #{email_matches.id}, получатель {email_matches.receiver.full_name}"
            )
            return email_matches

    # 2. Поиск по точному совпадению телефона
    if norm_phone and len(norm_phone) >= 10:
        # Получаем все заявки с телефонами
        phone_candidates = Application.objects.filter(
            receiver__isnull=False
        ).exclude(candidate_phone='').order_by('created_at')

        for app in phone_candidates:
            if normalize_phone(app.candidate_phone) == norm_phone:
                logger.info(
                    f"Найден кандидат по телефону '{norm_phone}': "
                    f"заявка #{app.id}, получатель {app.receiver.full_name}"
                )
                return app

    # 3. Поиск по точному совпадению telegram username
    if norm_telegram:
        telegram_matches = Application.objects.filter(
            receiver__isnull=False
        ).exclude(candidate_telegram_username='').order_by('created_at')

        for app in telegram_matches:
            if normalize_telegram_username(app.candidate_telegram_username) == norm_telegram:
                logger.info(
                    f"Найден кандидат по Telegram '@{norm_telegram}': "
                    f"заявка #{app.id}, получатель {app.receiver.full_name}"
                )
                return app

    # 4. Fuzzy matching по ФИО (для защиты от опечаток)
    if norm_name:
        # Получаем все заявки с похожими именами (для оптимизации берем последние 1000)
        name_candidates = Application.objects.filter(
            receiver__isnull=False
        ).order_by('-created_at')[:1000]

        best_match = None
        best_similarity = 0.0

        for app in name_candidates:
            app_norm_name = normalize_name(app.candidate_full_name)
            similarity = calculate_similarity(norm_name, app_norm_name)

            if similarity > best_similarity:
                best_similarity = similarity
                best_match = app

        # Если нашли совпадение выше порога
        if best_match and best_similarity >= name_similarity_threshold:
            logger.info(
                f"Найден кандидат по ФИО (сходство {best_similarity:.2%}): "
                f"'{candidate_full_name}' ~ '{best_match.candidate_full_name}', "
                f"заявка #{best_match.id}, получатель {best_match.receiver.full_name}"
            )
            return best_match

    # Кандидат не найден
    logger.info(
        f"Кандидат '{candidate_full_name}' не найден в базе (новый кандидат)"
    )
    return None
