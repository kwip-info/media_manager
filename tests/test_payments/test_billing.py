"""Tests for payments and feature gating."""

import pytest

from core.feature_gates import FeatureGate, TIER_FEATURES, TIER_INFO


class TestFeatureGate:
    def test_tier_features_defined(self):
        assert "free" in TIER_FEATURES
        assert "starter" in TIER_FEATURES
        assert "professional" in TIER_FEATURES
        assert "enterprise" in TIER_FEATURES

    def test_free_has_basics(self):
        features = TIER_FEATURES["free"]
        assert "content_create" in features
        assert "content_list" in features
        assert "search" in features

    def test_free_lacks_premium(self):
        features = TIER_FEATURES["free"]
        assert "analytics" not in features
        assert "api_access" not in features
        assert "campaigns" not in features

    def test_starter_includes_campaigns(self):
        features = TIER_FEATURES["starter"]
        assert "campaigns" in features
        assert "integrations" in features

    def test_professional_includes_analytics(self):
        features = TIER_FEATURES["professional"]
        assert "analytics" in features
        assert "trends" in features
        assert "api_access" in features

    def test_enterprise_includes_all(self):
        features = TIER_FEATURES["enterprise"]
        assert "sso" in features
        assert "white_label" in features
        assert "custom_workflows" in features

    def test_tier_hierarchy(self):
        """Higher tiers should include all features of lower tiers."""
        free = TIER_FEATURES["free"]
        starter = TIER_FEATURES["starter"]
        pro = TIER_FEATURES["professional"]
        enterprise = TIER_FEATURES["enterprise"]

        assert free.issubset(starter)
        assert starter.issubset(pro)
        assert pro.issubset(enterprise)

    @pytest.mark.django_db
    def test_default_tier_is_free(self, user):
        gate = FeatureGate()
        assert gate.get_user_tier(user) == "free"

    @pytest.mark.django_db
    def test_has_feature_free_user(self, user):
        gate = FeatureGate()
        assert gate.has_feature(user, "content_create") is True
        assert gate.has_feature(user, "analytics") is False

    @pytest.mark.django_db
    def test_subscription_changes_tier(self, user):
        from payments.models import Subscription

        Subscription.objects.create(user=user, tier="professional", status="active")

        gate = FeatureGate()
        assert gate.get_user_tier(user) == "professional"
        assert gate.has_feature(user, "analytics") is True


class TestTierInfo:
    def test_all_tiers_have_info(self):
        for tier in TIER_FEATURES:
            assert tier in TIER_INFO

    def test_free_is_zero_price(self):
        assert TIER_INFO["free"]["price_monthly"] == 0

    def test_prices_increase(self):
        prices = [TIER_INFO[t]["price_monthly"] for t in ("free", "starter", "professional", "enterprise")]
        assert prices == sorted(prices)


@pytest.mark.django_db
class TestBillingViews:
    def test_billing_page_loads(self, auth_client):
        resp = auth_client.get("/billing/")
        assert resp.status_code == 200
        assert b"Billing" in resp.content

    def test_billing_shows_plans(self, auth_client):
        resp = auth_client.get("/billing/")
        assert b"Free" in resp.content
        assert b"Starter" in resp.content
        assert b"Professional" in resp.content

    def test_checkout_simulated(self, auth_client):
        resp = auth_client.post("/billing/checkout/", {"tier": "starter"})
        assert resp.status_code == 302  # Redirect after simulated checkout

    def test_cancel_subscription(self, auth_client, user):
        from payments.models import Subscription
        Subscription.objects.create(user=user, tier="starter", status="active")

        resp = auth_client.post("/billing/cancel/")
        assert resp.status_code == 302

        sub = Subscription.objects.get(user=user)
        assert sub.status == "canceled"
        assert sub.tier == "free"
