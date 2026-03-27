"""Tests for analytics and trends services."""

import pytest

from integrations.analytics import AnalyticsService
from integrations.trends import TrendsService


class TestTrendsService:
    def test_get_all_trends(self):
        svc = TrendsService()
        data = svc.get_trends()
        assert "trends" in data
        assert "fetched_at" in data
        assert len(data["trends"]) == 6  # All platforms

    def test_get_trends_single_platform(self):
        svc = TrendsService()
        data = svc.get_trends(platform="twitter", limit=5)
        assert "twitter" in data["trends"]
        assert len(data["trends"]["twitter"]) <= 5

    def test_trends_have_required_fields(self):
        svc = TrendsService()
        data = svc.get_trends(platform="youtube", limit=3)
        for trend in data["trends"]["youtube"]:
            assert "topic" in trend
            assert "category" in trend
            assert "volume" in trend
            assert "mentions" in trend
            assert "growth_pct" in trend

    def test_suggested_hashtags(self):
        svc = TrendsService()
        hashtags = svc.get_suggested_hashtags("twitter", limit=5)
        assert isinstance(hashtags, list)
        assert len(hashtags) <= 5
        for h in hashtags:
            assert h.startswith("#")

    def test_suggested_hashtags_unknown_platform(self):
        svc = TrendsService()
        hashtags = svc.get_suggested_hashtags("myspace")
        assert hashtags == []


@pytest.mark.django_db
class TestAnalyticsService:
    def test_pull_analytics(self, principal_id):
        from core.services import get_services
        from scoped.identity.context import ScopedContext

        svc = get_services()
        principal = svc["principals"].get_principal(principal_id)

        with ScopedContext(principal=principal):
            obj, _ = svc["manager"].create(
                object_type="generic_content",
                owner_id=principal_id,
                data={"title": "Test"},
            )

        analytics_svc = AnalyticsService(
            svc["backend"], svc["manager"], svc["audit_writer"]
        )

        with ScopedContext(principal=principal):
            result = analytics_svc.pull_analytics(
                obj.id, "youtube", {"access_token": "sim"}, principal_id
            )

        assert result["platform"] == "youtube"
        assert "metrics" in result
        assert result["metrics"]["views"] >= 0

    def test_simulated_metrics_vary_by_platform(self):
        # _generate_simulated_metrics doesn't need a backend
        analytics_svc = AnalyticsService(None, None, None)
        yt_metrics = analytics_svc._generate_simulated_metrics("youtube")
        tw_metrics = analytics_svc._generate_simulated_metrics("twitter")

        assert "watch_time_hours" in yt_metrics
        assert "retweets" in tw_metrics
        assert "watch_time_hours" not in tw_metrics
