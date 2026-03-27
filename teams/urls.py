"""URL routes for the teams app."""

from django.urls import path

from . import views

urlpatterns = [
    path("create/", views.create_team, name="team_create"),
    path("members/", views.members, name="team_members"),
    path("settings/", views.settings, name="team_settings"),
    path("invite/<str:token>/accept/", views.accept_invite, name="accept_invite"),
    path("members/remove/", views.remove_member, name="remove_member"),
]
