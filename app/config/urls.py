from django.contrib import admin
from django.urls import path
from ninja_extra import NinjaExtraAPI

# Initialize NinjaExtra API
api = NinjaExtraAPI(
    title="HR Database Bot API",
    version="1.0.0",
    description="API для HR Database Bot",
)

# Register API routers here
from core.api.applications import router as applications_router

api.add_router("", applications_router)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", api.urls),
]
