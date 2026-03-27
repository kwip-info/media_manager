"""Template tags and filters for the media_manager application.

Provides formatting, icon mapping, and display utilities tailored
for a media management platform built on the Scoped framework.
"""

from __future__ import annotations

import json
from datetime import datetime

from django import template

register = template.Library()


@register.filter
def format_dt(value):
    """Format a datetime or ISO string for display."""
    if value is None:
        return ""
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except (ValueError, TypeError):
            return value
    if isinstance(value, datetime):
        return value.strftime("%b %d, %Y %H:%M")
    return str(value)


@register.filter
def time_ago(value):
    """Format a datetime as relative time (e.g., '2 hours ago')."""
    if value is None:
        return ""
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except (ValueError, TypeError):
            return value
    if not isinstance(value, datetime):
        return str(value)

    from django.utils import timezone

    now = timezone.now()
    if timezone.is_naive(value):
        value = timezone.make_aware(value)
    delta = now - value
    seconds = delta.total_seconds()

    if seconds < 60:
        return "just now"
    if seconds < 3600:
        mins = int(seconds // 60)
        return f"{mins}m ago"
    if seconds < 86400:
        hours = int(seconds // 3600)
        return f"{hours}h ago"
    days = int(seconds // 86400)
    if days == 1:
        return "yesterday"
    if days < 30:
        return f"{days}d ago"
    return value.strftime("%b %d, %Y")


@register.filter
def pretty_json(value):
    """Format a dict/JSON value for display."""
    if value is None:
        return "{}"
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return value
    try:
        return json.dumps(value, indent=2, default=str)
    except (TypeError, ValueError):
        return str(value)


@register.filter
def state_color(state):
    """Map a content stage/state to a Tailwind color class.

    Covers the media content lifecycle: draft -> in_review -> approved ->
    scheduled -> published, plus error/terminal states.
    """
    if hasattr(state, "value"):
        state = state.value
    state = str(state).upper()
    colors = {
        # Media content lifecycle
        "DRAFT": "slate",
        "IN_REVIEW": "yellow",
        "APPROVED": "blue",
        "SCHEDULED": "purple",
        "PUBLISHED": "green",
        "FAILED": "red",
        # General states
        "ACTIVE": "green",
        "PENDING": "yellow",
        "COMPLETED": "green",
        "SUCCEEDED": "green",
        "RUNNING": "blue",
        "QUEUED": "yellow",
        "DEPLOYING": "blue",
        "DEPLOYED": "green",
        "PROMOTED": "green",
        # Error/terminal states
        "DENIED": "red",
        "REVOKED": "red",
        "REJECTED": "red",
        "ARCHIVED": "gray",
        "CANCELLED": "gray",
        "ROLLED_BACK": "orange",
        # Notification states
        "UNREAD": "blue",
        "READ": "gray",
        # Rule effects
        "ALLOW": "green",
        "DENY": "red",
        # Scope roles
        "VIEWER": "blue",
        "EDITOR": "yellow",
        "ADMIN": "orange",
        "OWNER": "green",
    }
    return colors.get(state, "gray")


@register.filter
def stage_icon(stage):
    """Map a content stage to a descriptive icon character."""
    if hasattr(stage, "value"):
        stage = stage.value
    stage = str(stage).lower()
    icons = {
        "draft": "pencil",
        "in_review": "eye",
        "approved": "check-circle",
        "scheduled": "clock",
        "published": "globe",
        "failed": "x-circle",
        "archived": "archive",
    }
    return icons.get(stage, "circle")


@register.filter
def truncate_id(value, length=8):
    """Truncate a UUID/hex ID for display."""
    if value is None:
        return ""
    s = str(value)
    if len(s) > length:
        return s[:length] + "..."
    return s


@register.filter
def file_icon(extension):
    """Map a file extension to an icon name.

    Supports common media file types: video, image, audio, and documents.
    """
    if extension is None:
        return "file"
    ext = str(extension).lower().lstrip(".")
    video_exts = {"mp4", "mov", "avi", "mkv", "webm", "wmv", "flv", "m4v"}
    image_exts = {"jpg", "jpeg", "png", "gif", "webp", "svg", "bmp", "tiff"}
    audio_exts = {"mp3", "wav", "aac", "flac", "ogg", "m4a", "wma"}
    doc_exts = {"pdf", "doc", "docx", "txt", "rtf", "odt", "md"}

    if ext in video_exts:
        return "film"
    if ext in image_exts:
        return "photo"
    if ext in audio_exts:
        return "music"
    if ext in doc_exts:
        return "file"
    return "file"


@register.filter
def format_bytes(value):
    """Format a byte count as human-readable file size."""
    if value is None:
        return "0 B"
    try:
        size = int(value)
    except (ValueError, TypeError):
        return str(value)

    if size < 0:
        return "0 B"

    units = ["B", "KB", "MB", "GB", "TB"]
    for unit in units:
        if size < 1024:
            if unit == "B":
                return f"{size} {unit}"
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} PB"


@register.filter
def get_item(dictionary, key):
    """Get an item from a dict in a template."""
    if isinstance(dictionary, dict):
        return dictionary.get(key)
    return None


@register.filter
def platform_icon(platform):
    """Map a publishing platform to an icon name."""
    if platform is None:
        return "globe"
    platform = str(platform).lower()
    icons = {
        "youtube": "play-circle",
        "linkedin": "briefcase",
        "twitter": "message-circle",
        "x": "message-circle",
        "instagram": "camera",
        "facebook": "thumbs-up",
        "tiktok": "music",
        "vimeo": "video",
        "twitch": "tv",
        "spotify": "headphones",
        "apple_podcasts": "mic",
        "podcast": "mic",
    }
    return icons.get(platform, "globe")


@register.filter
def enum_display(value):
    """Display an enum value nicely — extract .value for Enum types, pass strings through."""
    if hasattr(value, "value"):
        return str(value.value).replace("_", " ").title()
    return str(value).replace("_", " ").title()
