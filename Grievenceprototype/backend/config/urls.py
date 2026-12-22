from django.contrib import admin
from django.urls import path
from ninja import NinjaAPI

from apps.complaints.api import router


api = NinjaAPI(
    title="Odisha Energy Grievance API",
    version="1.0.0",
    description="Complaint intake, tracking, analytics and officer workflows.",
)
api.add_router("", router)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", api.urls),
]
