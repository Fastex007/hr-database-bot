"""API endpoints для работы с заявками"""
from ninja import Router
from django.http import HttpResponse
from django.shortcuts import get_object_or_404

from core.models import Application
from core.utils.minio_client import get_minio_client

router = Router()


@router.get("/applications/{application_id}/download-cv/")
def download_cv(request, application_id: int):
    """Скачать CV файл заявки"""
    application = get_object_or_404(Application, id=application_id)

    # Получаем файл из MinIO
    minio_client = get_minio_client()
    success, file_data, error = minio_client.get_file(application.cv_file_path)

    if not success:
        return HttpResponse(f"Ошибка при получении файла: {error}", status=500)

    # Возвращаем файл
    response = HttpResponse(file_data, content_type=application.cv_mime_type)
    response["Content-Disposition"] = f'attachment; filename="{application.cv_file_name}"'
    return response
