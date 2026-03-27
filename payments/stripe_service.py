"""Stripe service — handles checkout, billing portal, and webhook processing.

When STRIPE_SECRET_KEY is not set, all operations run in simulation mode
so the app works without a Stripe account during development.
"""

import json
import logging
from datetime import datetime, timezone, timedelta

from django.conf import settings

logger = logging.getLogger(__name__)

# Stripe price IDs — map tier names to Stripe price objects
# These should be configured in your Stripe dashboard
TIER_PRICE_IDS = {
    "starter": settings.STRIPE_SECRET_KEY and "price_starter_monthly",
    "professional": settings.STRIPE_SECRET_KEY and "price_professional_monthly",
    "enterprise": settings.STRIPE_SECRET_KEY and "price_enterprise_monthly",
}


def _get_stripe():
    """Import and configure stripe, or return None if not available."""
    if not settings.STRIPE_SECRET_KEY:
        return None
    try:
        import stripe
        stripe.api_key = settings.STRIPE_SECRET_KEY
        return stripe
    except ImportError:
        logger.warning("stripe package not installed")
        return None


def create_checkout_session(user, tier, success_url, cancel_url):
    """Create a Stripe Checkout session for a subscription.

    Returns a dict with 'url' (redirect URL) or 'error'.
    In simulation mode, returns a simulated success URL.
    """
    stripe = _get_stripe()

    if not stripe:
        # Simulation mode
        return {"url": f"{success_url}?session_id=sim_session_{tier}_{user.id}", "simulated": True}

    from .models import Subscription

    sub, _ = Subscription.objects.get_or_create(user=user, defaults={"tier": "free"})

    try:
        # Get or create Stripe customer
        if not sub.stripe_customer_id:
            customer = stripe.Customer.create(
                email=user.email,
                name=user.get_full_name() or user.username,
                metadata={"user_id": str(user.id)},
            )
            sub.stripe_customer_id = customer.id
            sub.save()

        price_id = TIER_PRICE_IDS.get(tier)
        if not price_id:
            return {"error": f"Unknown tier: {tier}"}

        session = stripe.checkout.Session.create(
            customer=sub.stripe_customer_id,
            payment_method_types=["card"],
            line_items=[{"price": price_id, "quantity": 1}],
            mode="subscription",
            success_url=success_url,
            cancel_url=cancel_url,
            metadata={"user_id": str(user.id), "tier": tier},
        )
        return {"url": session.url}

    except Exception as e:
        logger.error("Stripe checkout error: %s", str(e))
        return {"error": str(e)}


def create_billing_portal_session(user, return_url):
    """Create a Stripe billing portal session for subscription management.

    Returns a dict with 'url' or 'error'.
    """
    stripe = _get_stripe()

    if not stripe:
        return {"url": return_url, "simulated": True}

    from .models import Subscription

    try:
        sub = Subscription.objects.get(user=user)
        if not sub.stripe_customer_id:
            return {"error": "No Stripe customer found"}

        session = stripe.billing_portal.Session.create(
            customer=sub.stripe_customer_id,
            return_url=return_url,
        )
        return {"url": session.url}

    except Subscription.DoesNotExist:
        return {"error": "No subscription found"}
    except Exception as e:
        logger.error("Stripe portal error: %s", str(e))
        return {"error": str(e)}


def handle_webhook_event(payload, sig_header):
    """Process a Stripe webhook event.

    Returns (success: bool, message: str).
    """
    stripe = _get_stripe()

    if not stripe:
        return False, "Stripe not configured"

    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
        )
    except Exception as e:
        return False, f"Webhook signature verification failed: {e}"

    from .models import PaymentEvent, Subscription

    # Deduplicate
    if PaymentEvent.objects.filter(stripe_event_id=event.id).exists():
        return True, "Event already processed"

    event_type = event.type
    data_object = event.data.object

    # Record the event
    payment_event = PaymentEvent.objects.create(
        stripe_event_id=event.id,
        event_type=event_type,
        data=json.loads(str(event.data)),
    )

    if event_type == "checkout.session.completed":
        _handle_checkout_completed(data_object, payment_event)
    elif event_type == "customer.subscription.updated":
        _handle_subscription_updated(data_object, payment_event)
    elif event_type == "customer.subscription.deleted":
        _handle_subscription_deleted(data_object, payment_event)
    elif event_type == "invoice.payment_failed":
        _handle_payment_failed(data_object, payment_event)

    payment_event.processed = True
    payment_event.save()

    return True, f"Processed {event_type}"


def _handle_checkout_completed(session, payment_event):
    """Handle successful checkout — activate subscription."""
    from .models import Subscription
    from django.contrib.auth.models import User

    user_id = session.get("metadata", {}).get("user_id")
    tier = session.get("metadata", {}).get("tier", "starter")

    if not user_id:
        return

    try:
        user = User.objects.get(id=int(user_id))
        sub, _ = Subscription.objects.get_or_create(user=user)
        sub.tier = tier
        sub.status = "active"
        sub.stripe_subscription_id = session.get("subscription", "")
        sub.stripe_customer_id = session.get("customer", "")
        sub.current_period_start = datetime.now(timezone.utc)
        sub.current_period_end = datetime.now(timezone.utc) + timedelta(days=30)
        sub.save()
        payment_event.user = user
        payment_event.save()
    except User.DoesNotExist:
        logger.warning("User %s not found for checkout", user_id)


def _handle_subscription_updated(subscription_obj, payment_event):
    """Handle subscription update from Stripe."""
    from .models import Subscription

    try:
        sub = Subscription.objects.get(
            stripe_subscription_id=subscription_obj.get("id", "")
        )
        sub.status = subscription_obj.get("status", sub.status)
        sub.cancel_at_period_end = subscription_obj.get("cancel_at_period_end", False)
        sub.save()
        payment_event.user = sub.user
        payment_event.save()
    except Subscription.DoesNotExist:
        pass


def _handle_subscription_deleted(subscription_obj, payment_event):
    """Handle subscription cancellation."""
    from .models import Subscription

    try:
        sub = Subscription.objects.get(
            stripe_subscription_id=subscription_obj.get("id", "")
        )
        sub.status = "canceled"
        sub.tier = "free"
        sub.save()
        payment_event.user = sub.user
        payment_event.save()
    except Subscription.DoesNotExist:
        pass


def _handle_payment_failed(invoice, payment_event):
    """Handle failed payment — mark subscription as past due."""
    from .models import Subscription

    customer_id = invoice.get("customer", "")
    if not customer_id:
        return

    try:
        sub = Subscription.objects.get(stripe_customer_id=customer_id)
        sub.status = "past_due"
        sub.save()
        payment_event.user = sub.user
        payment_event.save()
    except Subscription.DoesNotExist:
        pass


def simulate_subscription(user, tier):
    """Simulate a subscription activation for development/demo.

    Used when Stripe is not configured.
    """
    from .models import Subscription

    sub, _ = Subscription.objects.get_or_create(user=user)
    sub.tier = tier
    sub.status = "active"
    sub.stripe_customer_id = f"cus_sim_{user.id}"
    sub.stripe_subscription_id = f"sub_sim_{user.id}_{tier}"
    sub.current_period_start = datetime.now(timezone.utc)
    sub.current_period_end = datetime.now(timezone.utc) + timedelta(days=30)
    sub.save()
    return sub
