"""Integrations URL configuration -- platform connections and OAuth flows."""

from django.urls import path

from . import views

urlpatterns = [
    path("", views.integration_list, name="integration_list"),
    # Generic connect for any platform
    path("<str:platform>/connect/", views.connect_platform, name="connect_platform"),
    # Legacy routes (redirect to generic)
    path("youtube/connect/", views.connect_youtube, name="connect_youtube"),
    path("linkedin/connect/", views.connect_linkedin, name="connect_linkedin"),
    # Connection management
    path("<int:pk>/disconnect/", views.disconnect, name="disconnect_integration"),
    path("<int:pk>/test/", views.test_connection, name="test_connection"),
]
