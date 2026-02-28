from django.contrib import admin
from django.urls import path
from ninja import NinjaAPI

from barcode.views import router as barcode_router

api = NinjaAPI(
    title="Barcode API",
    description="API for checking barcode numbers",
    version="1.0.0",
)

api.add_router("/barcode/", barcode_router)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", api.urls),
]
