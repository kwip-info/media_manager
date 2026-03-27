"""Trends service — surfaces trending topics and hashtags per platform.

Will connect to real platform trend APIs when integrations are implemented.
Currently returns empty results.
"""

from datetime import datetime, timezone


class TrendsService:
    """Surface trending topics and hashtags from social platforms.

    Returns empty results until real platform trend APIs are connected.
    """

    def get_trends(self, platform=None, limit=10):
        """Get trending topics, optionally filtered by platform.

        Returns a dict indicating no real data is available yet.
        """
        return {
            "trends": {},
            "available": False,
            "message": "Trend data requires active API connections to each platform.",
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        }

    def get_suggested_hashtags(self, platform, topic=None, limit=5):
        """Suggest hashtags based on current trends for a platform.

        Returns empty list until real API integrations are in place.
        """
        return []
