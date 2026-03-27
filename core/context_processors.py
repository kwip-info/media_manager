"""Template context processors for Scoped integration in media_manager."""

from __future__ import annotations


def scoped_context(request):
    """Add Scoped-related context to every template.

    Provides:
    - scoped_principal: the current Scoped Principal (or None)
    - current_team: the user's primary team/scope (first active scope)
    - unread_count: number of unread notifications
    """
    principal = None
    if hasattr(request, "scoped_context"):
        ctx = request.scoped_context
        principal = ctx.principal if ctx else None

    current_team = None
    unread_count = 0

    if principal:
        try:
            from scoped.contrib.django import get_backend

            backend = get_backend()

            # Find the user's primary team (first active scope they belong to)
            rows = backend.fetch_all(
                """
                SELECT s.id, s.name
                FROM scopes s
                JOIN scope_memberships sm ON sm.scope_id = s.id
                WHERE sm.principal_id = ?
                  AND s.lifecycle = 'ACTIVE'
                ORDER BY s.created_at ASC
                LIMIT 1
                """,
                (principal.id,),
            )
            if rows:
                current_team = {"id": rows[0]["id"], "name": rows[0]["name"]}

            # Unread notification count
            count_rows = backend.fetch_all(
                "SELECT COUNT(*) as cnt FROM notifications "
                "WHERE recipient_id = ? AND status = 'unread'",
                (principal.id,),
            )
            if count_rows:
                unread_count = count_rows[0]["cnt"]
        except Exception:
            pass

    return {
        "scoped_principal": principal,
        "current_team": current_team,
        "unread_count": unread_count,
    }
