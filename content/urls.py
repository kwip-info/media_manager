from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("content/", views.content_list, name="content_list"),
    path("content/create/", views.content_create, name="content_create"),
    path("content/<str:object_id>/edit/", views.content_edit, name="content_edit"),
    path("content/<str:object_id>/", views.content_detail, name="content_detail"),
    path("campaigns/", views.campaign_list, name="campaign_list"),
    path("campaigns/create/", views.campaign_create, name="campaign_create"),
    path("campaigns/<str:campaign_id>/", views.campaign_detail, name="campaign_detail"),
    path("content/<str:object_id>/analytics/", views.content_analytics, name="content_analytics"),
    path("calendar/", views.calendar_view, name="calendar"),
    path("trends/", views.trends_view, name="trends"),
    path("search/", views.content_search, name="content_search"),
    path("review/", views.review_pending, name="review_pending"),
    path("audit/", views.audit_list, name="audit_list"),
    path("notifications/", views.notifications_list, name="notifications_list"),
]
