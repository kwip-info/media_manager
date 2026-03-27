"""Principal resolver for Scoped's Django middleware.

This function is referenced by SCOPED_PRINCIPAL_RESOLVER in settings.py.
It maps the Django session user to the corresponding Scoped Principal.
"""

from __future__ import annotations


def resolve_principal(request):
    """Resolve a Scoped Principal from a Django request.

    Called by ScopedContextMiddleware on every request. Returns a Principal
    object or None (which means no ScopedContext is set for the request).
    """
    if not hasattr(request, "user") or not request.user.is_authenticated:
        return None

    from core.models import UserPrincipalMapping

    try:
        mapping = UserPrincipalMapping.objects.get(user=request.user)
    except UserPrincipalMapping.DoesNotExist:
        return None

    from scoped.contrib._base import resolve_principal_from_id
    from scoped.contrib.django import get_backend

    return resolve_principal_from_id(get_backend(), mapping.principal_id)
