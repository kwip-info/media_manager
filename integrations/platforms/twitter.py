from .base import PlatformAdapter


class TwitterAdapter(PlatformAdapter):
    """Twitter/X publishing adapter. V1: simulated."""

    def publish(self, content_data: dict, credentials: dict) -> dict:
        # No real API integration yet
        return {
            "status": "pending",
            "simulated": True,
            "message": "Twitter/X API not yet connected. Content saved and ready to publish when API credentials are configured.",
        }

    def validate_credentials(self, credentials: dict) -> bool:
        return bool(credentials.get("access_token"))

    def get_content_requirements(self) -> dict:
        return {
            "text": {"required": True, "max_length": 280, "description": "Tweet text"},
            "media_urls": {"required": False, "max_length": None, "description": "Up to 4 media attachments"},
        }

    def get_analytics(self, content_id: str, credentials: dict) -> dict:
        # No real API integration yet — return empty to signal no data
        return {}
