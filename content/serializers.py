"""REST API serializers for content and campaign objects."""

from rest_framework import serializers


class ContentSerializer(serializers.Serializer):
    """Serializes a Scoped content object for API responses."""
    id = serializers.CharField(read_only=True)
    object_type = serializers.CharField(read_only=True)
    owner_id = serializers.CharField(read_only=True)
    created_at = serializers.CharField(read_only=True)
    title = serializers.CharField(source="data.title", default="")
    description = serializers.CharField(source="data.description", default="")
    content_type = serializers.CharField(source="data.content_type", default="")
    tags = serializers.ListField(source="data.tags", child=serializers.CharField(), default=[])
    due_date = serializers.CharField(source="data.due_date", default="")
    campaign_id = serializers.CharField(source="data.campaign_id", default="")
    stage = serializers.CharField(default="")


class ContentCreateSerializer(serializers.Serializer):
    """Validates content creation input."""
    title = serializers.CharField(max_length=255)
    description = serializers.CharField(required=False, default="")
    content_type = serializers.ChoiceField(
        choices=[
            "youtube_video", "linkedin_post", "twitter_post",
            "instagram_post", "tiktok_video", "facebook_post", "generic_content",
        ],
        default="generic_content",
    )
    body = serializers.CharField(required=False, default="")
    tags = serializers.ListField(child=serializers.CharField(), required=False, default=[])
    due_date = serializers.CharField(required=False, default="")
    campaign_id = serializers.CharField(required=False, default="")


class CampaignSerializer(serializers.Serializer):
    """Serializes a Scoped campaign object for API responses."""
    id = serializers.CharField(read_only=True)
    owner_id = serializers.CharField(read_only=True)
    created_at = serializers.CharField(read_only=True)
    name = serializers.CharField(source="data.name", default="")
    goal = serializers.CharField(source="data.goal", default="")
    status = serializers.CharField(source="data.status", default="active")
    deadline = serializers.CharField(source="data.deadline", default="")
    content_count = serializers.IntegerField(default=0)


class CampaignCreateSerializer(serializers.Serializer):
    """Validates campaign creation input."""
    name = serializers.CharField(max_length=255)
    goal = serializers.CharField(required=False, default="")
    deadline = serializers.CharField(required=False, default="")
    status = serializers.ChoiceField(
        choices=["active", "paused", "completed"],
        default="active",
    )


class AnalyticsSerializer(serializers.Serializer):
    """Serializes analytics snapshot data."""
    platform = serializers.CharField()
    display_name = serializers.CharField()
    metrics = serializers.DictField()
    pulled_at = serializers.CharField()


class TrendSerializer(serializers.Serializer):
    """Serializes a single trend item."""
    topic = serializers.CharField()
    category = serializers.CharField()
    volume = serializers.CharField()
    mentions = serializers.IntegerField()
    growth_pct = serializers.FloatField()


class PlatformConnectionSerializer(serializers.Serializer):
    """Serializes a platform connection."""
    id = serializers.IntegerField(read_only=True)
    platform = serializers.CharField()
    platform_display = serializers.CharField(source="get_platform_display")
    account_name = serializers.CharField()
    account_id = serializers.CharField()
    is_active = serializers.BooleanField()
    connected_at = serializers.DateTimeField()


class PublishResultSerializer(serializers.Serializer):
    """Serializes a publish result."""
    platform = serializers.CharField()
    status = serializers.CharField()
    account_name = serializers.CharField(required=False, default="")
    error = serializers.CharField(required=False, default="")
    message = serializers.CharField(required=False, default="")
    simulated = serializers.BooleanField(required=False, default=False)
    post_id = serializers.CharField(required=False, default="")
