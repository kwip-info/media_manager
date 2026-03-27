"""Org-level admin service — cross-scope administrative operations.

Provides admin queries that operate across scopes (teams) for platform
administrators who need to manage users, subscriptions, and system health.
"""

from core.services import get_services


class OrgAdminService:
    """Administrative operations for platform-level management."""

    def __init__(self):
        svc = get_services()
        self.backend = svc["backend"]
        self.principals = svc["principals"]
        self.scopes = svc["scopes"]

    def get_user_count(self):
        """Total registered users (Django auth)."""
        from django.contrib.auth.models import User
        return User.objects.count()

    def get_active_user_count(self):
        """Users who have logged in at least once."""
        from django.contrib.auth.models import User
        return User.objects.filter(last_login__isnull=False).count()

    def get_team_count(self):
        """Total active teams (scopes)."""
        row = self.backend.fetch_one(
            "SELECT COUNT(*) as cnt FROM scopes WHERE lifecycle = 'ACTIVE'"
        )
        return row["cnt"] if row else 0

    def get_content_count(self):
        """Total content objects (non-tombstoned)."""
        row = self.backend.fetch_one(
            "SELECT COUNT(*) as cnt FROM scoped_objects WHERE lifecycle = 'ACTIVE' AND object_type != 'campaign' AND object_type != 'analytics_snapshot'"
        )
        return row["cnt"] if row else 0

    def get_connection_count(self):
        """Total active platform connections."""
        from integrations.models import PlatformConnection
        return PlatformConnection.objects.filter(is_active=True).count()

    def get_connections_by_platform(self):
        """Active connections grouped by platform."""
        from integrations.models import PlatformConnection
        from django.db.models import Count
        return dict(
            PlatformConnection.objects.filter(is_active=True)
            .values_list("platform")
            .annotate(count=Count("id"))
            .order_by("-count")
        )

    def get_subscription_stats(self):
        """Subscription tier counts. Returns empty dict if payments not set up."""
        try:
            from payments.models import Subscription
            from django.db.models import Count
            return dict(
                Subscription.objects.filter(status="active")
                .values_list("tier")
                .annotate(count=Count("id"))
                .order_by("-count")
            )
        except Exception:
            return {}

    def get_recent_audit_entries(self, limit=20):
        """Most recent audit log entries."""
        rows = self.backend.fetch_all(
            "SELECT * FROM audit_trail ORDER BY sequence DESC LIMIT ?",
            (limit,),
        )
        return rows
