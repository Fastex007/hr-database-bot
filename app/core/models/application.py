from django.db import models
from .user import TelegramUser


class Application(models.Model):
    """Модель заявки на вакансию"""

    STATUS_CHOICES = [
        ("new", "Новая"),
        ("in_review", "На рассмотрении"),
        ("accepted", "Принята"),
        ("rejected", "Отклонена"),
    ]

    # Связь с пользователем, который отправил заявку
    sender = models.ForeignKey(
        TelegramUser,
        on_delete=models.CASCADE,
        related_name="sent_applications",
        verbose_name="Отправитель"
    )

    # Связь с получателем, которому назначена заявка (round-robin)
    receiver = models.ForeignKey(
        TelegramUser,
        on_delete=models.SET_NULL,
        related_name="received_applications",
        verbose_name="Получатель",
        null=True,
        blank=True,
        help_text="Получатель, которому назначена заявка по очереди"
    )

    # Шаг 1: ID вакансии
    vacancy_id = models.CharField(max_length=255, verbose_name="ID вакансии")

    # Шаг 2: Наименование компании
    company_name = models.CharField(max_length=500, verbose_name="Наименование компании")

    # Шаг 3: ФИО кандидата
    candidate_full_name = models.CharField(max_length=500, verbose_name="ФИО кандидата")

    # Шаг 5: Рейт в час (рублей с НДС)
    hourly_rate = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name="Рейт в час (₽ с НДС)",
        help_text="Стоимость часа работы специалиста в рублях с учетом НДС"
    )

    # Шаг 6: Оценка по требованиям
    requirements_notes = models.TextField(verbose_name="Соответствие требованиям")

    # Шаг 7: Дополнительные данные по специалисту
    candidate_additional_info = models.TextField(
        verbose_name="Дополнительная информация (исходный текст)",
        blank=True,
        help_text="Исходный текст из шага 7 как ввел пользователь"
    )
    candidate_location = models.CharField(max_length=500, verbose_name="Локация", blank=True)
    candidate_birth_date = models.DateField(verbose_name="Дата рождения", null=True, blank=True)
    candidate_email = models.EmailField(max_length=255, verbose_name="Личная почта", blank=True)
    candidate_phone = models.CharField(max_length=50, verbose_name="Личный телефон", blank=True)
    candidate_telegram_username = models.CharField(
        max_length=255,
        verbose_name="Telegram username",
        blank=True,
        help_text="Указывается если настройки приватности скрывают username"
    )

    # CV файл
    cv_file_name = models.CharField(max_length=500, verbose_name="Имя файла CV")
    cv_file_path = models.CharField(max_length=1000, verbose_name="Путь к файлу в MinIO")
    cv_file_size = models.BigIntegerField(verbose_name="Размер файла (байты)")
    cv_mime_type = models.CharField(max_length=100, default="application/vnd.openxmlformats-officedocument.wordprocessingml.document", verbose_name="MIME тип")

    # Статус заявки
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="new",
        verbose_name="Статус"
    )

    # Комментарий к заявке (может добавить получатель)
    comment = models.TextField(blank=True, null=True, verbose_name="Комментарий")

    # Временные метки
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")

    class Meta:
        db_table = "applications"
        verbose_name = "Заявка"
        verbose_name_plural = "Заявки"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["-created_at"]),
            models.Index(fields=["vacancy_id"]),
            models.Index(fields=["status"]),
            models.Index(fields=["company_name"]),
            models.Index(fields=["receiver"]),
            # Индексы для поиска дубликатов кандидатов
            models.Index(fields=["candidate_email"]),
            models.Index(fields=["candidate_phone"]),
            models.Index(fields=["candidate_telegram_username"]),
            models.Index(fields=["candidate_full_name"]),
        ]

    def __str__(self):
        return f"Заявка #{self.id} - {self.candidate_full_name} ({self.company_name}) на вакансию {self.vacancy_id}"

    def get_cv_download_url(self):
        """Получить URL для скачивания CV"""
        from django.conf import settings
        return f"{settings.DOMAIN}/api/applications/{self.id}/download-cv/"
