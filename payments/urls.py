"""Payment URL configuration."""

from django.urls import path

from . import views

urlpatterns = [
    path("", views.billing, name="billing"),
    path("checkout/", views.checkout, name="checkout"),
    path("success/", views.checkout_success, name="checkout_success"),
    path("portal/", views.billing_portal, name="billing_portal"),
    path("cancel/", views.cancel_subscription, name="cancel_subscription"),
    path("webhook/", views.stripe_webhook, name="stripe_webhook"),
]
