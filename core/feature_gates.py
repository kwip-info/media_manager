"""Feature gating — controls access to features based on subscription tier.

Defines which features are available at each subscription tier and provides
a simple API to check feature access for a user.
"""

# Tier definitions — each tier includes all features from lower tiers
TIER_FEATURES = {
    "free": {
        "content_create",
        "content_list",
        "search",
        "teams_basic",
    },
    "starter": {
        "content_create",
        "content_list",
        "search",
        "teams_basic",
        "campaigns",
        "integrations",
        "publishing",
        "due_dates",
        "tagging",
    },
    "professional": {
        "content_create",
        "content_list",
        "search",
        "teams_basic",
        "campaigns",
        "integrations",
        "publishing",
        "due_dates",
        "tagging",
        "analytics",
        "trends",
        "api_access",
        "teams_advanced",
        "bulk_operations",
    },
    "enterprise": {
        "content_create",
        "content_list",
        "search",
        "teams_basic",
        "campaigns",
        "integrations",
        "publishing",
        "due_dates",
        "tagging",
        "analytics",
        "trends",
        "api_access",
        "teams_advanced",
        "bulk_operations",
        "custom_workflows",
        "audit_export",
        "sso",
        "priority_support",
        "white_label",
    },
}

# Display names and pricing for billing UI
TIER_INFO = {
    "free": {
        "name": "Free",
        "price_monthly": 0,
        "description": "Get started with basic content management",
    },
    "starter": {
        "name": "Starter",
        "price_monthly": 29,
        "description": "For growing creators and small teams",
    },
    "professional": {
        "name": "Professional",
        "price_monthly": 79,
        "description": "Advanced analytics and team collaboration",
    },
    "enterprise": {
        "name": "Enterprise",
        "price_monthly": 199,
        "description": "Full platform with custom workflows and SSO",
    },
}


class FeatureGate:
    """Check feature access for users based on their subscription tier."""

    def get_user_tier(self, user):
        """Determine the subscription tier for a user.

        Returns the tier string (free, starter, professional, enterprise).
        """
        try:
            from payments.models import Subscription
            sub = Subscription.objects.filter(
                user=user, status="active"
            ).order_by("-created_at").first()
            if sub:
                return sub.tier
        except Exception:
            pass

        return "free"

    def has_feature(self, user, feature_name):
        """Check if a user has access to a feature."""
        tier = self.get_user_tier(user)
        features = TIER_FEATURES.get(tier, TIER_FEATURES["free"])
        return feature_name in features

    def get_features(self, user):
        """Get all features available to a user."""
        tier = self.get_user_tier(user)
        return TIER_FEATURES.get(tier, TIER_FEATURES["free"])

    def get_tier_info(self, tier=None):
        """Get display info for a tier, or all tiers."""
        if tier:
            return TIER_INFO.get(tier)
        return TIER_INFO
