"""Management команда для запуска Telegram бота"""
from django.core.management.base import BaseCommand
from telegram_bot.bot import main


class Command(BaseCommand):
    help = "Запуск Telegram бота"

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS("Запуск Telegram бота..."))
        try:
            main()
        except KeyboardInterrupt:
            self.stdout.write(self.style.WARNING("\nОстановка бота..."))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Ошибка при запуске бота: {e}"))
