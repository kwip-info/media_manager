"""Tests for platform adapters and the adapter registry."""

import pytest

from integrations.platforms.registry import (
    PLATFORM_ADAPTERS,
    PLATFORM_DISPLAY_NAMES,
    get_adapter,
)
from integrations.platforms.base import PlatformAdapter


class TestAdapterRegistry:
    def test_all_six_platforms_registered(self):
        assert len(PLATFORM_ADAPTERS) == 6
        expected = {"youtube", "linkedin", "twitter", "instagram", "tiktok", "facebook"}
        assert set(PLATFORM_ADAPTERS.keys()) == expected

    def test_all_have_display_names(self):
        for key in PLATFORM_ADAPTERS:
            assert key in PLATFORM_DISPLAY_NAMES

    def test_get_adapter_returns_instance(self):
        for platform in PLATFORM_ADAPTERS:
            adapter = get_adapter(platform)
            assert isinstance(adapter, PlatformAdapter)

    def test_get_adapter_unknown_raises(self):
        with pytest.raises(ValueError, match="Unknown platform"):
            get_adapter("myspace")


class TestYouTubeAdapter:
    def test_publish(self):
        adapter = get_adapter("youtube")
        result = adapter.publish(
            {"title": "Test Video", "description": "A test"},
            {"access_token": "simulated"},
        )
        assert result["status"] == "published"
        assert "platform_id" in result

    def test_validate_credentials(self):
        adapter = get_adapter("youtube")
        assert adapter.validate_credentials({"access_token": "test"}) is True
        assert adapter.validate_credentials({}) is False

    def test_content_requirements(self):
        adapter = get_adapter("youtube")
        reqs = adapter.get_content_requirements()
        assert isinstance(reqs, dict)

    def test_get_analytics(self):
        adapter = get_adapter("youtube")
        analytics = adapter.get_analytics("content_123", {"access_token": "test"})
        assert isinstance(analytics, dict)


class TestTwitterAdapter:
    def test_publish(self):
        adapter = get_adapter("twitter")
        result = adapter.publish(
            {"body": "Hello Twitter!"},
            {"access_token": "simulated"},
        )
        assert result["status"] == "published"

    def test_content_requirements(self):
        adapter = get_adapter("twitter")
        reqs = adapter.get_content_requirements()
        assert "text" in reqs
        assert reqs["text"]["max_length"] == 280


class TestInstagramAdapter:
    def test_publish(self):
        adapter = get_adapter("instagram")
        result = adapter.publish(
            {"body": "Hello Insta!", "media_urls": ["http://example.com/img.jpg"]},
            {"access_token": "simulated"},
        )
        assert result["status"] == "published"


class TestTikTokAdapter:
    def test_publish(self):
        adapter = get_adapter("tiktok")
        result = adapter.publish(
            {"body": "Hello TikTok!", "media_urls": ["http://example.com/vid.mp4"]},
            {"access_token": "simulated"},
        )
        assert result["status"] == "published"


class TestFacebookAdapter:
    def test_publish(self):
        adapter = get_adapter("facebook")
        result = adapter.publish(
            {"body": "Hello Facebook!"},
            {"access_token": "simulated"},
        )
        assert result["status"] == "published"


class TestLinkedInAdapter:
    def test_publish(self):
        adapter = get_adapter("linkedin")
        result = adapter.publish(
            {"title": "Post", "body": "Hello LinkedIn!"},
            {"access_token": "simulated"},
        )
        assert result["status"] == "published"
