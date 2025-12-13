from django.contrib import admin
from django.utils.html import format_html
from .models import TelegramUser, Application


@admin.register(TelegramUser)
class TelegramUserAdmin(admin.ModelAdmin):
    list_display = [
        "id",
        "telegram_id",
        "username",
        "full_name_display",
        "is_receiver",
        "is_active",
        "created_at",
    ]
    list_filter = ["is_receiver", "is_active", "created_at"]
    search_fields = ["telegram_id", "username", "first_name", "last_name"]
    list_editable = ["is_receiver", "is_active"]
    readonly_fields = ["telegram_id", "created_at", "updated_at"]
    ordering = ["-created_at"]

    fieldsets = (
        (
            "Информация о пользователе",
            {
                "fields": (
                    "telegram_id",
                    "username",
                    "first_name",
                    "last_name",
                )
            },
        ),
        (
            "Настройки",
            {
                "fields": (
                    "is_receiver",
                    "is_active",
                )
            },
        ),
        (
            "Временные метки",
            {
                "fields": (
                    "created_at",
                    "updated_at",
                ),
                "classes": ("collapse",),
            },
        ),
    )

    def full_name_display(self, obj):
        return obj.full_name

    full_name_display.short_description = "Полное имя"


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = [
        "id",
        "vacancy_id",
        "company_name",
        "candidate_full_name",
        "hourly_rate_display",
        "sender_display",
        "receiver_display",
        "status",
        "created_at",
    ]
    list_filter = ["status", "created_at", "company_name"]
    search_fields = [
        "vacancy_id",
        "company_name",
        "candidate_full_name",
        "candidate_email",
        "candidate_phone",
        "candidate_location",
        "sender__username",
        "sender__telegram_id",
    ]
    readonly_fields = [
        "sender",
        "receiver",
        "cv_file_name",
        "cv_file_path",
        "cv_file_size",
        "cv_mime_type",
        "created_at",
        "updated_at",
        "download_link",
        "formatted_application_info",
    ]
    list_editable = ["status"]
    ordering = ["-created_at"]
    date_hierarchy = "created_at"

    fieldsets = (
        (
            "Основная информация",
            {
                "fields": (
                    "sender",
                    "receiver",
                    "status",
                    "vacancy_id",
                    "company_name",
                    "hourly_rate",
                )
            },
        ),
        (
            "Информация о кандидате",
            {
                "fields": (
                    "candidate_full_name",
                    "candidate_location",
                    "candidate_birth_date",
                    "candidate_email",
                    "candidate_phone",
                    "candidate_telegram_username",
                )
            },
        ),
        (
            "Оценка и требования",
            {
                "fields": ("requirements_notes",)
            },
        ),
        (
            "CV файл",
            {
                "fields": (
                    "cv_file_name",
                    "cv_file_path",
                    "cv_file_size",
                    "cv_mime_type",
                    "download_link",
                )
            },
        ),
        (
            "Комментарий менеджера",
            {
                "fields": ("comment",)
            },
        ),
        (
            "Временные метки",
            {
                "fields": (
                    "created_at",
                    "updated_at",
                ),
                "classes": ("collapse",),
            },
        ),
        (
            "Полная информация",
            {
                "fields": ("formatted_application_info",),
                "classes": ("collapse",),
                "description": "Сводная информация о заявке в читаемом формате",
            },
        ),
    )

    def sender_display(self, obj):
        return obj.sender.full_name

    sender_display.short_description = "Отправитель"

    def receiver_display(self, obj):
        if obj.receiver:
            return obj.receiver.full_name
        return "-"

    receiver_display.short_description = "Получатель"

    def hourly_rate_display(self, obj):
        return format_html('<span style="font-weight: bold; color: #4CAF50;">{} ₽/час</span>', obj.hourly_rate)

    hourly_rate_display.short_description = "Рейт"
    hourly_rate_display.admin_order_field = "hourly_rate"

    def status_display(self, obj):
        colors = {
            "new": "#2196F3",
            "in_review": "#FF9800",
            "accepted": "#4CAF50",
            "rejected": "#F44336",
        }
        color = colors.get(obj.status, "#9E9E9E")
        return format_html(
            '<span style="color: {}; font-weight: bold;">{}</span>',
            color,
            obj.get_status_display(),
        )

    status_display.short_description = "Статус"

    def download_link(self, obj):
        if obj.id:
            url = obj.get_cv_download_url()
            return format_html('<a href="{}" target="_blank" class="button">📥 Скачать CV</a>', url)
        return "-"

    download_link.short_description = "Скачать CV"

    def formatted_application_info(self, obj):
        """Форматированная информация о заявке"""
        if not obj.id:
            return "-"

        info_parts = [
            f"<h3>Заявка #{obj.id}</h3>",
            f"<p><strong>Статус:</strong> {obj.get_status_display()}</p>",
            "<hr>",
            "<h4>Вакансия</h4>",
            f"<p><strong>ID вакансии:</strong> {obj.vacancy_id}</p>",
            f"<p><strong>Компания:</strong> {obj.company_name}</p>",
            f"<p><strong>Рейт:</strong> {obj.hourly_rate} ₽/час (с НДС)</p>",
            "<hr>",
            "<h4>Кандидат</h4>",
            f"<p><strong>ФИО:</strong> {obj.candidate_full_name}</p>",
        ]

        if obj.candidate_location:
            info_parts.append(f"<p><strong>Локация:</strong> {obj.candidate_location}</p>")
        if obj.candidate_birth_date:
            info_parts.append(
                f"<p><strong>Дата рождения:</strong> {obj.candidate_birth_date.strftime('%d.%m.%Y')}</p>"
            )
        if obj.candidate_email:
            info_parts.append(f"<p><strong>Email:</strong> {obj.candidate_email}</p>")
        if obj.candidate_phone:
            info_parts.append(f"<p><strong>Телефон:</strong> {obj.candidate_phone}</p>")
        if obj.candidate_telegram_username:
            info_parts.append(f"<p><strong>Telegram:</strong> @{obj.candidate_telegram_username}</p>")

        info_parts.extend(
            [
                "<hr>",
                "<h4>Оценка по требованиям</h4>",
                f"<p style='white-space: pre-wrap;'>{obj.requirements_notes}</p>",
                "<hr>",
                "<h4>CV файл</h4>",
                f"<p><strong>Имя файла:</strong> {obj.cv_file_name}</p>",
                f"<p><strong>Размер:</strong> {obj.cv_file_size / 1024:.1f} KB</p>",
                "<hr>",
                "<h4>Отправитель</h4>",
                f"<p><strong>Отправил:</strong> {obj.sender.full_name}</p>",
                f"<p><strong>Дата создания:</strong> {obj.created_at.strftime('%d.%m.%Y %H:%M:%S')}</p>",
            ]
        )

        if obj.comment:
            info_parts.extend(
                [
                    "<hr>",
                    "<h4>Комментарий менеджера</h4>",
                    f"<p style='white-space: pre-wrap;'>{obj.comment}</p>",
                ]
            )

        return format_html("".join(info_parts))

    formatted_application_info.short_description = "Полная информация о заявке"

    def has_add_permission(self, request):
        # Заявки создаются только через бота
        return False

    def has_delete_permission(self, request, obj=None):
        # Разрешаем удаление только суперпользователям
        return request.user.is_superuser
