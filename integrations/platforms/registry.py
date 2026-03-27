from .youtube import YouTubeAdapter
from .linkedin import LinkedInAdapter
from .twitter import TwitterAdapter
from .instagram import InstagramAdapter
from .tiktok import TikTokAdapter
from .facebook import FacebookAdapter

PLATFORM_ADAPTERS = {
    "youtube": YouTubeAdapter,
    "linkedin": LinkedInAdapter,
    "twitter": TwitterAdapter,
    "instagram": InstagramAdapter,
    "tiktok": TikTokAdapter,
    "facebook": FacebookAdapter,
}

PLATFORM_DISPLAY_NAMES = {
    "youtube": "YouTube",
    "linkedin": "LinkedIn",
    "twitter": "Twitter / X",
    "instagram": "Instagram",
    "tiktok": "TikTok",
    "facebook": "Facebook",
}

PLATFORM_COLORS = {
    "youtube": {"bg": "red", "icon_class": "text-red-600", "bg_class": "bg-red-50"},
    "linkedin": {"bg": "blue", "icon_class": "text-blue-600", "bg_class": "bg-blue-50"},
    "twitter": {"bg": "sky", "icon_class": "text-sky-500", "bg_class": "bg-sky-50"},
    "instagram": {"bg": "pink", "icon_class": "text-pink-600", "bg_class": "bg-pink-50"},
    "tiktok": {"bg": "slate", "icon_class": "text-slate-900", "bg_class": "bg-slate-100"},
    "facebook": {"bg": "blue", "icon_class": "text-blue-700", "bg_class": "bg-blue-50"},
}


def get_adapter(platform_name: str):
    """Get an adapter instance for the given platform."""
    cls = PLATFORM_ADAPTERS.get(platform_name)
    if cls is None:
        raise ValueError(f"Unknown platform: {platform_name}")
    return cls()
