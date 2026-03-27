from abc import ABC, abstractmethod


class PlatformAdapter(ABC):
    """Base class for platform publishing adapters."""

    @abstractmethod
    def publish(self, content_data: dict, credentials: dict) -> dict:
        """Publish content to the platform. Returns result dict."""
        ...

    @abstractmethod
    def validate_credentials(self, credentials: dict) -> bool:
        """Check if credentials are valid."""
        ...

    def get_content_requirements(self) -> dict:
        """Return platform-specific content field requirements.

        Returns a dict mapping field names to requirement info:
        {"field_name": {"required": bool, "max_length": int|None, "description": str}}
        """
        return {}

    def get_analytics(self, content_id: str, credentials: dict) -> dict:
        """Pull metrics for published content. Default: empty."""
        return {}
