from .base import PlatformAdapter


class YouTubeAdapter(PlatformAdapter):
    """YouTube publishing adapter. V1: simulated."""

    def publish(self, content_data: dict, credentials: dict) -> dict:
        # No real API integration yet
        return {
            "status": "pending",
            "simulated": True,
            "message": "YouTube API not yet connected. Content saved and ready to publish when API credentials are configured.",
        }

    def validate_credentials(self, credentials: dict) -> bool:
        return bool(credentials.get("access_token"))
