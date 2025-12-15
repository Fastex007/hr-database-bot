"""Утилита для работы с MinIO"""
import io
import logging
import time
from typing import Optional, Tuple
from datetime import timedelta

from django.conf import settings
from minio import Minio
from minio.error import S3Error

logger = logging.getLogger(__name__)


class MinIOClient:
    """Клиент для работы с MinIO"""

    def __init__(self):
        self.client = Minio(
            settings.MINIO_ENDPOINT,
            access_key=settings.MINIO_ACCESS_KEY,
            secret_key=settings.MINIO_SECRET_KEY,
            secure=settings.MINIO_USE_SSL,
        )
        self.bucket_name = settings.MINIO_BUCKET_NAME
        self._ensure_bucket_exists()

    def _ensure_bucket_exists(self, max_retries: int = 3, retry_delay: int = 2):
        """Создать bucket если не существует (с retry логикой)"""
        for attempt in range(max_retries):
            try:
                if not self.client.bucket_exists(self.bucket_name):
                    self.client.make_bucket(self.bucket_name)
                    logger.info(f"Bucket {self.bucket_name} создан")
                else:
                    logger.info(f"Bucket {self.bucket_name} уже существует")
                return
            except S3Error as e:
                logger.warning(
                    f"Попытка {attempt + 1}/{max_retries} - Ошибка при проверке/создании bucket: {e}"
                )
                if attempt < max_retries - 1:
                    time.sleep(retry_delay)
                else:
                    logger.error(f"Не удалось создать bucket после {max_retries} попыток: {e}")
            except Exception as e:
                logger.warning(
                    f"Попытка {attempt + 1}/{max_retries} - Неожиданная ошибка при проверке bucket: {e}"
                )
                if attempt < max_retries - 1:
                    time.sleep(retry_delay)
                else:
                    logger.error(f"Не удалось подключиться к MinIO после {max_retries} попыток: {e}")

    def upload_file(
        self, file_data: bytes, file_name: str, content_type: str = "application/octet-stream",
        max_retries: int = 3, retry_delay: int = 2
    ) -> Tuple[bool, Optional[str], Optional[str]]:
        """
        Загрузить файл в MinIO (с retry логикой)

        Args:
            file_data: Данные файла в байтах
            file_name: Имя файла
            content_type: MIME тип файла
            max_retries: Максимальное количество попыток
            retry_delay: Задержка между попытками в секундах

        Returns:
            Tuple[bool, Optional[str], Optional[str]]: (успех, путь к файлу, сообщение об ошибке)
        """
        # Генерируем уникальное имя файла с timestamp
        import uuid
        from datetime import datetime

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        unique_filename = f"{timestamp}_{uuid.uuid4().hex[:8]}_{file_name}"
        object_name = f"cv/{unique_filename}"

        for attempt in range(max_retries):
            try:
                file_stream = io.BytesIO(file_data)
                file_size = len(file_data)

                self.client.put_object(
                    self.bucket_name,
                    object_name,
                    file_stream,
                    file_size,
                    content_type=content_type,
                )

                logger.info(f"Файл {file_name} успешно загружен как {object_name}")
                return True, object_name, None

            except S3Error as e:
                logger.warning(
                    f"Попытка {attempt + 1}/{max_retries} - Ошибка S3 при загрузке файла: {e}"
                )
                if attempt < max_retries - 1:
                    time.sleep(retry_delay)
                else:
                    error_msg = f"Ошибка при загрузке файла после {max_retries} попыток: {e}"
                    logger.error(error_msg)
                    return False, None, error_msg
            except Exception as e:
                logger.warning(
                    f"Попытка {attempt + 1}/{max_retries} - Неожиданная ошибка при загрузке файла: {e}"
                )
                if attempt < max_retries - 1:
                    time.sleep(retry_delay)
                else:
                    error_msg = f"Неожиданная ошибка при загрузке файла после {max_retries} попыток: {e}"
                    logger.error(error_msg)
                    return False, None, error_msg

        # На случай если цикл завершился без return (не должно произойти)
        return False, None, "Неизвестная ошибка при загрузке файла"

    def get_file(self, object_name: str) -> Tuple[bool, Optional[bytes], Optional[str]]:
        """
        Получить файл из MinIO

        Args:
            object_name: Путь к файлу в MinIO

        Returns:
            Tuple[bool, Optional[bytes], Optional[str]]: (успех, данные файла, сообщение об ошибке)
        """
        try:
            response = self.client.get_object(self.bucket_name, object_name)
            file_data = response.read()
            response.close()
            response.release_conn()

            logger.info(f"Файл {object_name} успешно получен")
            return True, file_data, None

        except S3Error as e:
            error_msg = f"Ошибка при получении файла: {e}"
            logger.error(error_msg)
            return False, None, error_msg
        except Exception as e:
            error_msg = f"Неожиданная ошибка при получении файла: {e}"
            logger.error(error_msg)
            return False, None, error_msg

    def get_presigned_url(self, object_name: str, expires: timedelta = timedelta(hours=1)) -> Optional[str]:
        """
        Получить presigned URL для скачивания файла

        Args:
            object_name: Путь к файлу в MinIO
            expires: Время жизни ссылки

        Returns:
            Optional[str]: URL для скачивания или None
        """
        try:
            url = self.client.presigned_get_object(
                self.bucket_name,
                object_name,
                expires=expires,
            )
            return url
        except S3Error as e:
            logger.error(f"Ошибка при создании presigned URL: {e}")
            return None

    def delete_file(self, object_name: str) -> Tuple[bool, Optional[str]]:
        """
        Удалить файл из MinIO

        Args:
            object_name: Путь к файлу в MinIO

        Returns:
            Tuple[bool, Optional[str]]: (успех, сообщение об ошибке)
        """
        try:
            self.client.remove_object(self.bucket_name, object_name)
            logger.info(f"Файл {object_name} успешно удален")
            return True, None
        except S3Error as e:
            error_msg = f"Ошибка при удалении файла: {e}"
            logger.error(error_msg)
            return False, error_msg


# Singleton instance
_minio_client: Optional[MinIOClient] = None


def get_minio_client() -> MinIOClient:
    """Получить singleton instance MinIO клиента"""
    global _minio_client
    if _minio_client is None:
        _minio_client = MinIOClient()
    return _minio_client
