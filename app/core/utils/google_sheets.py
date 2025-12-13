"""Утилита для работы с Google Sheets"""
import logging
from typing import Optional
from datetime import datetime

import gspread
from google.oauth2.service_account import Credentials
from django.conf import settings

logger = logging.getLogger(__name__)


class GoogleSheetsClient:
    """Клиент для работы с Google Sheets"""

    def __init__(self):
        self.client = None
        self.spreadsheet = None
        self._initialize_client()

    def _initialize_client(self):
        """Инициализация клиента Google Sheets"""
        try:
            if not settings.GOOGLE_SHEETS_CREDENTIALS_FILE:
                logger.warning("GOOGLE_SHEETS_CREDENTIALS_FILE не указан в настройках")
                return

            if not settings.GOOGLE_SHEETS_SPREADSHEET_ID:
                logger.warning("GOOGLE_SHEETS_SPREADSHEET_ID не указан в настройках")
                return

            # Определяем scope для работы с Google Sheets
            scopes = [
                "https://www.googleapis.com/auth/spreadsheets",
                "https://www.googleapis.com/auth/drive",
            ]

            # Создаем credentials из JSON файла
            creds = Credentials.from_service_account_file(
                settings.GOOGLE_SHEETS_CREDENTIALS_FILE, scopes=scopes
            )

            # Создаем клиент
            self.client = gspread.authorize(creds)

            # Открываем таблицу
            self.spreadsheet = self.client.open_by_key(settings.GOOGLE_SHEETS_SPREADSHEET_ID)

            logger.info("Google Sheets клиент успешно инициализирован")

        except FileNotFoundError:
            logger.error(f"Файл credentials не найден: {settings.GOOGLE_SHEETS_CREDENTIALS_FILE}")
        except Exception as e:
            logger.error(f"Ошибка при инициализации Google Sheets клиента: {e}")

    def add_application(self, application) -> bool:
        """
        Добавить заявку в Google Sheets (вкладка "Кандидаты партнеров")

        Args:
            application: Объект заявки Application

        Returns:
            bool: True если успешно, False если ошибка
        """
        if not self.client or not self.spreadsheet:
            logger.warning("Google Sheets клиент не инициализирован")
            return False

        try:
            # Получаем вкладку "Кандидаты партнеров"
            try:
                worksheet = self.spreadsheet.worksheet("Кандидаты партнеров")
            except gspread.exceptions.WorksheetNotFound:
                logger.error("Вкладка 'Кандидаты партнеров' не найдена в Google Sheets")
                return False

            # Формируем данные для добавления в соответствии со структурой таблицы
            # Структура колонок:
            # A - Норм парт
            # B - Партнер (компания)
            # C - ФИО
            # D - Должность
            # E - Грейд
            # F - ID вакансий
            # G - Статус
            # H - Комментарий
            # I - Ставка
            # J - Ответственный
            # K - Дата неймчека

            # Формируем данные НАЧИНАЯ С КОЛОНКИ B (пропускаем колонку A с формулой "Норм парт")
            row_data = [
                application.company_name,  # B - Партнер (компания)
                application.candidate_full_name,  # C - ФИО кандидата
                "",  # D - Должность (пустое, заполнят вручную)
                "",  # E - Грейд (пустое, заполнят вручную)
                application.vacancy_id,  # F - ID вакансий
                "Получено CV",  # G - Статус (автоматически ставим "Получено CV")
                "",  # H - Комментарий (пустое)
                float(application.hourly_rate),  # I - Ставка
                application.receiver.full_name if application.receiver else "",  # J - Ответственный
                "",  # K - Дата неймчека (пустое)
            ]

            # Находим первую пустую строку
            next_row = len(worksheet.get_all_values()) + 1

            # Записываем данные начиная с колонки B (пропускаем A)
            # Диапазон: B{next_row}:K{next_row}
            cell_range = f'B{next_row}:K{next_row}'
            worksheet.update(cell_range, [row_data], value_input_option='USER_ENTERED')

            logger.info(
                f"Заявка #{application.id} успешно добавлена в Google Sheets "
                f"(вкладка 'Кандидаты партнеров'): {application.candidate_full_name} "
                f"от {application.company_name}, ответственный: {application.receiver.full_name if application.receiver else 'не назначен'}"
            )
            return True

        except Exception as e:
            logger.error(f"Ошибка при добавлении заявки в Google Sheets: {e}", exc_info=True)
            return False

    def update_application_status(self, application_id: int, status: str, comment: Optional[str] = None) -> bool:
        """
        Обновить статус заявки в Google Sheets

        Args:
            application_id: ID заявки
            status: Новый статус
            comment: Комментарий (опционально)

        Returns:
            bool: True если успешно, False если ошибка
        """
        if not self.client or not self.spreadsheet:
            logger.warning("Google Sheets клиент не инициализирован")
            return False

        try:
            worksheet = self.spreadsheet.worksheet("Заявки")

            # Ищем строку с нужным ID
            cell = worksheet.find(str(application_id))
            if not cell:
                logger.warning(f"Заявка #{application_id} не найдена в Google Sheets")
                return False

            row = cell.row

            # Обновляем статус (колонка 3)
            worksheet.update_cell(row, 3, status)

            # Обновляем комментарий если указан (колонка 17)
            if comment:
                worksheet.update_cell(row, 17, comment)

            logger.info(f"Статус заявки #{application_id} обновлен в Google Sheets")
            return True

        except Exception as e:
            logger.error(f"Ошибка при обновлении статуса заявки в Google Sheets: {e}")
            return False


# Singleton instance
_google_sheets_client: Optional[GoogleSheetsClient] = None


def get_google_sheets_client() -> GoogleSheetsClient:
    """Получить singleton instance Google Sheets клиента"""
    global _google_sheets_client
    if _google_sheets_client is None:
        _google_sheets_client = GoogleSheetsClient()
    return _google_sheets_client
