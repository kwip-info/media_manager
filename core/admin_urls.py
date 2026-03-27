"""Platform admin URL configuration."""

from django.urls import path

from . import admin_views

urlpatterns = [
    path("", admin_views.platform_dashboard, name="platform_dashboard"),
]
