"""Payment views — billing page, checkout, portal, and Stripe webhook."""

import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import render, redirect
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from core.feature_gates import FeatureGate, TIER_INFO

from .models import Subscription
from . import stripe_service


@login_required
def billing(request):
    """Show current subscription and available plans."""
    gate = FeatureGate()
    current_tier = gate.get_user_tier(request.user)
    current_features = gate.get_features(request.user)

    try:
        subscription = Subscription.objects.get(user=request.user)
    except Subscription.DoesNotExist:
        subscription = None

    plans = []
    for tier_key, info in TIER_INFO.items():
        plans.append({
            "key": tier_key,
            "name": info["name"],
            "price": info["price_monthly"],
            "description": info["description"],
            "is_current": tier_key == current_tier,
            "is_upgrade": _tier_rank(tier_key) > _tier_rank(current_tier),
        })

    context = {
        "subscription": subscription,
        "current_tier": current_tier,
        "current_features": current_features,
        "plans": plans,
        "stripe_configured": bool(settings.STRIPE_SECRET_KEY),
    }
    return render(request, "payments/billing.html", context)


@login_required
@require_POST
def checkout(request):
    """Create a Stripe checkout session and redirect."""
    tier = request.POST.get("tier", "starter")

    if tier not in ("starter", "professional", "enterprise"):
        messages.error(request, "Invalid plan selected.")
        return redirect("billing")

    success_url = request.build_absolute_uri("/billing/success/")
    cancel_url = request.build_absolute_uri("/billing/")

    result = stripe_service.create_checkout_session(
        request.user, tier, success_url, cancel_url
    )

    if "error" in result:
        messages.error(request, f"Checkout error: {result['error']}")
        return redirect("billing")

    if result.get("simulated"):
        # In simulation mode, directly activate the subscription
        stripe_service.simulate_subscription(request.user, tier)
        messages.success(request, f"Subscribed to {TIER_INFO[tier]['name']} plan (simulated).")
        return redirect("billing")

    return redirect(result["url"])


@login_required
def checkout_success(request):
    """Handle successful checkout return."""
    messages.success(request, "Your subscription is now active.")
    return redirect("billing")


@login_required
@require_POST
def billing_portal(request):
    """Redirect to Stripe billing portal for subscription management."""
    return_url = request.build_absolute_uri("/billing/")
    result = stripe_service.create_billing_portal_session(request.user, return_url)

    if "error" in result:
        messages.error(request, f"Portal error: {result['error']}")
        return redirect("billing")

    if result.get("simulated"):
        messages.info(request, "Billing portal is not available in simulation mode.")
        return redirect("billing")

    return redirect(result["url"])


@login_required
@require_POST
def cancel_subscription(request):
    """Cancel the current subscription (simulated mode)."""
    try:
        sub = Subscription.objects.get(user=request.user)
        sub.tier = "free"
        sub.status = "canceled"
        sub.cancel_at_period_end = True
        sub.save()
        messages.success(request, "Your subscription has been canceled.")
    except Subscription.DoesNotExist:
        messages.error(request, "No active subscription found.")

    return redirect("billing")


@csrf_exempt
@require_POST
def stripe_webhook(request):
    """Handle Stripe webhook events."""
    payload = request.body
    sig_header = request.META.get("HTTP_STRIPE_SIGNATURE", "")

    success, message = stripe_service.handle_webhook_event(payload, sig_header)

    if success:
        return HttpResponse(message, status=200)
    return HttpResponseBadRequest(message)


def _tier_rank(tier):
    ranks = {"free": 0, "starter": 1, "professional": 2, "enterprise": 3}
    return ranks.get(tier, 0)
