from django.db import models


class TelegramUser(models.Model):
    """Модель пользователя Telegram бота"""

    telegram_id = models.BigIntegerField(unique=True, verbose_name="Telegram ID")
    username = models.CharField(max_length=255, blank=True, null=True, verbose_name="Username")
    first_name = models.CharField(max_length=255, blank=True, null=True, verbose_name="Имя")
    last_name = models.CharField(max_length=255, blank=True, null=True, verbose_name="Фамилия")

    is_receiver = models.BooleanField(default=False, verbose_name="Получатель заявок")
    is_active = models.BooleanField(default=True, verbose_name="Активен")

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата регистрации")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")

    class Meta:
        db_table = "telegram_users"
        verbose_name = "Пользователь Telegram"
        verbose_name_plural = "Пользователи Telegram"
        ordering = ["-created_at"]

    def __str__(self):
        if self.username:
            return f"@{self.username} ({self.telegram_id})"
        name = self.first_name or ""
        if self.last_name:
            name += f" {self.last_name}"
        return f"{name} ({self.telegram_id})".strip()

    @property
    def full_name(self):
        """Полное имя пользователя"""
        parts = []
        if self.first_name:
            parts.append(self.first_name)
        if self.last_name:
            parts.append(self.last_name)
        return " ".join(parts) or self.username or str(self.telegram_id)
