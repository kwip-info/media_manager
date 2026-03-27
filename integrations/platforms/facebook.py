from .base import PlatformAdapter


class FacebookAdapter(PlatformAdapter):
    """Facebook publishing adapter. V1: simulated."""

    def publish(self, content_data: dict, credentials: dict) -> dict:
        # No real API integration yet
        return {
            "status": "pending",
            "simulated": True,
            "message": "Facebook API not yet connected. Content saved and ready to publish when API credentials are configured.",
        }

    def validate_credentials(self, credentials: dict) -> bool:
        return bool(credentials.get("access_token"))

    def get_content_requirements(self) -> dict:
        return {
            "text": {"required": False, "max_length": 63206, "description": "Post text"},
            "link": {"required": False, "max_length": None, "description": "Link to share"},
            "image_url": {"required": False, "max_length": None, "description": "Image attachment"},
        }

    def get_analytics(self, content_id: str, credentials: dict) -> dict:
        # No real API integration yet — return empty to signal no data
        return {}
