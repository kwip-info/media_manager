"""REST API URL configuration — /api/v1/"""

from django.urls import path

from content import api_views

urlpatterns = [
    # Content
    path("content/", api_views.content_list_api, name="api_content_list"),
    path("content/<str:object_id>/", api_views.content_detail_api, name="api_content_detail"),
    path("content/<str:object_id>/analytics/", api_views.content_analytics_api, name="api_content_analytics"),
    path("content/<str:object_id>/publish/", api_views.publish_api, name="api_publish"),
    # Search
    path("search/", api_views.content_search_api, name="api_search"),
    # Campaigns
    path("campaigns/", api_views.campaign_list_api, name="api_campaign_list"),
    # Trends
    path("trends/", api_views.trends_api, name="api_trends"),
    path("hashtags/", api_views.suggested_hashtags_api, name="api_hashtags"),
    # Integrations
    path("connections/", api_views.connections_api, name="api_connections"),
]
