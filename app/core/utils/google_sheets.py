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
        self._vacancies_cache = {}  # Кэш для списка вакансий {ID: полное_название}
        self._cache_timestamp = None  # Время последнего обновления кэша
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

    def _load_vacancies_list(self) -> dict:
        """
        Загрузить список вакансий с вкладки "Наши проекты" (колонка A)

        Returns:
            dict: Словарь {ID: полное_название_с_ID}
        """
        if not self.client or not self.spreadsheet:
            logger.warning("Google Sheets клиент не инициализирован")
            return {}

        try:
            # Получаем вкладку "Наши проекты"
            try:
                worksheet = self.spreadsheet.worksheet("Наши проекты")
            except gspread.exceptions.WorksheetNotFound:
                logger.warning("Вкладка 'Наши проекты' не найдена в Google Sheets")
                return {}

            # Получаем все значения из колонки A
            # Колонка A содержит полные названия вакансий с ID в конце
            # Формат: "Название компании - Должность - ID"
            col_values = worksheet.col_values(1)  # Колонка A (индекс 1)

            vacancies = {}

            for vacancy_full_name in col_values[1:]:  # Пропускаем заголовок
                if not vacancy_full_name or not vacancy_full_name.strip():
                    continue

                vacancy_full_name = vacancy_full_name.strip()

                # Пытаемся извлечь ID из названия вакансии
                # Формат: "Лемана Про - Middle Аналитика логистики - 5554"
                import re

                # Ищем ID в конце строки (последовательность цифр после дефиса)
                match = re.search(r'-\s*(\d+)\s*$', vacancy_full_name)
                if match:
                    vacancy_id = match.group(1)
                    vacancies[vacancy_id] = vacancy_full_name
                    logger.debug(f"Найдена вакансия: ID={vacancy_id}, название={vacancy_full_name}")

            logger.info(f"Загружено {len(vacancies)} вакансий из вкладки 'Наши проекты' (колонка A)")
            return vacancies

        except Exception as e:
            logger.error(f"Ошибка при загрузке списка вакансий: {e}", exc_info=True)
            return {}

    def get_vacancy_full_name(self, vacancy_id: str) -> str:
        """
        Получить полное название вакансии по ID

        Args:
            vacancy_id: ID вакансии

        Returns:
            str: Полное название вакансии с ID или сам ID, если не найдено
        """
        # Проверяем, нужно ли обновить кэш (если прошло больше 5 минут)
        from datetime import timedelta

        now = datetime.now()
        if (not self._cache_timestamp or
            not self._vacancies_cache or
            now - self._cache_timestamp > timedelta(minutes=5)):
            logger.info("Обновление кэша вакансий...")
            self._vacancies_cache = self._load_vacancies_list()
            self._cache_timestamp = now

        # Ищем вакансию в кэше
        vacancy_full_name = self._vacancies_cache.get(str(vacancy_id))

        if vacancy_full_name:
            logger.info(f"Найдено полное название для ID {vacancy_id}: {vacancy_full_name}")
            return vacancy_full_name
        else:
            logger.warning(f"Вакансия с ID {vacancy_id} не найдена в списке. Используется ID как есть.")
            return str(vacancy_id)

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

            # Получаем полное название вакансии по ID
            vacancy_full_name = self.get_vacancy_full_name(application.vacancy_id)

            # Формируем данные НАЧИНАЯ С КОЛОНКИ B (пропускаем колонку A с формулой "Норм парт")
            row_data = [
                application.company_name,  # B - Партнер (компания)
                application.candidate_full_name,  # C - ФИО кандидата
                "",  # D - Должность (пустое, заполнят вручную)
                "",  # E - Грейд (пустое, заполнят вручную)
                vacancy_full_name,  # F - ID вакансий (полное название или ID)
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

            # Добавляем запись в историю
            if application.receiver:
                self.add_history_entry(
                    responsible_name=application.receiver.full_name,
                    candidate_name=application.candidate_full_name,
                    vacancy_full_name=vacancy_full_name,
                    company_name=application.company_name,
                    action="Получено CV"
                )
            else:
                logger.warning("Ответственный не назначен, запись в историю не добавлена")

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

    def add_history_entry(
        self,
        responsible_name: str,
        candidate_name: str,
        vacancy_full_name: str,
        company_name: str,
        action: str = "Получено CV"
    ) -> bool:
        """
        Добавить запись в историю изменений

        Args:
            responsible_name: ФИО ответственного
            candidate_name: ФИО кандидата
            vacancy_full_name: Полное название вакансии с ID
            company_name: Название компании партнера
            action: Действие (по умолчанию "Получено CV")

        Returns:
            bool: True если успешно, False если ошибка
        """
        if not self.client or not self.spreadsheet:
            logger.warning("Google Sheets клиент не инициализирован")
            return False

        try:
            # Получаем вкладку "История"
            try:
                worksheet = self.spreadsheet.worksheet("История")
            except gspread.exceptions.WorksheetNotFound:
                logger.warning("Вкладка 'История' не найдена в Google Sheets")
                return False

            # Формируем запись для истории
            # Формат: A: Дата и время | B: ФИО ответственного | C: ФИО кандидата | D: Название вакансии | E: Компания | F: Действие
            timestamp = datetime.now().strftime("%d.%m.%Y %H:%M:%S")

            row_data = [
                timestamp,             # A: Дата и время
                responsible_name,      # B: ФИО ответственного
                candidate_name,        # C: ФИО кандидата
                vacancy_full_name,     # D: Полное название вакансии с ID
                company_name,          # E: Компания партнера
                action                 # F: Действие
            ]

            # Добавляем запись в конец таблицы
            worksheet.append_row(row_data, value_input_option='USER_ENTERED')

            logger.info(
                f"Запись добавлена в историю: {timestamp} | {responsible_name} | "
                f"{vacancy_full_name} | {company_name} | {action}"
            )
            return True

        except Exception as e:
            logger.error(f"Ошибка при добавлении записи в историю: {e}", exc_info=True)
            return False


# Singleton instance
_google_sheets_client: Optional[GoogleSheetsClient] = None


def get_google_sheets_client() -> GoogleSheetsClient:
    """Получить singleton instance Google Sheets клиента"""
    global _google_sheets_client
    if _google_sheets_client is None:
        _google_sheets_client = GoogleSheetsClient()
    return _google_sheets_client
