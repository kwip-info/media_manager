from .base import PlatformAdapter


class TikTokAdapter(PlatformAdapter):
    """TikTok publishing adapter. V1: simulated."""

    def publish(self, content_data: dict, credentials: dict) -> dict:
        # No real API integration yet
        return {
            "status": "pending",
            "simulated": True,
            "message": "TikTok API not yet connected. Content saved and ready to publish when API credentials are configured.",
        }

    def validate_credentials(self, credentials: dict) -> bool:
        return bool(credentials.get("access_token"))

    def get_content_requirements(self) -> dict:
        return {
            "video_url": {"required": True, "max_length": None, "description": "Video file (required)"},
            "description": {"required": False, "max_length": 2200, "description": "Video description"},
        }

    def get_analytics(self, content_id: str, credentials: dict) -> dict:
        # No real API integration yet — return empty to signal no data
        return {}
