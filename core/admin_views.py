"""Platform admin views — staff-only dashboard."""

from django.shortcuts import render

from core.admin_service import OrgAdminService
from core.decorators import org_admin_required


@org_admin_required
def platform_dashboard(request):
    """Platform-wide admin dashboard."""
    admin_svc = OrgAdminService()

    stats = {
        "user_count": admin_svc.get_user_count(),
        "active_user_count": admin_svc.get_active_user_count(),
        "team_count": admin_svc.get_team_count(),
        "content_count": admin_svc.get_content_count(),
        "connection_count": admin_svc.get_connection_count(),
        "connections_by_platform": admin_svc.get_connections_by_platform(),
        "subscription_stats": admin_svc.get_subscription_stats(),
    }

    recent_audit = admin_svc.get_recent_audit_entries(limit=15)

    context = {
        "stats": stats,
        "recent_audit": recent_audit,
    }
    return render(request, "admin/platform_dashboard.html", context)
