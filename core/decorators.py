"""Custom decorators for access control and feature gating."""

from functools import wraps

from django.http import HttpResponseForbidden
from django.shortcuts import redirect
from django.contrib import messages


def org_admin_required(view_func):
    """Restrict view to Django staff/superusers (platform admins)."""
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("login")
        if not (request.user.is_staff or request.user.is_superuser):
            messages.error(request, "You do not have permission to access this page.")
            return redirect("dashboard")
        return view_func(request, *args, **kwargs)
    return wrapper


def feature_required(feature_name):
    """Restrict view to users whose subscription includes the named feature.

    Checks FeatureGate for the user's subscription tier. If the feature is
    not enabled, redirects to the billing page with an upgrade prompt.
    """
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect("login")

            # Staff always have all features
            if request.user.is_staff or request.user.is_superuser:
                return view_func(request, *args, **kwargs)

            from core.feature_gates import FeatureGate
            gate = FeatureGate()

            if not gate.has_feature(request.user, feature_name):
                messages.warning(
                    request,
                    f"The \"{feature_name}\" feature requires an upgraded plan."
                )
                return redirect("billing")

            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator
