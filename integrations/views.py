import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404

from core.models import UserPrincipalMapping
from core.services import get_services

from .models import PlatformConnection
from .platforms.registry import PLATFORM_ADAPTERS, PLATFORM_DISPLAY_NAMES


def _get_principal_id(user):
    """Resolve the Scoped principal ID for a Django user."""
    try:
        mapping = UserPrincipalMapping.objects.get(user=user)
        return mapping.principal_id
    except UserPrincipalMapping.DoesNotExist:
        return None


# Platform-specific form field configs for the generic connect template
PLATFORM_FORM_FIELDS = {
    "youtube": [
        {"name": "account_name", "label": "Channel Name", "placeholder": "My YouTube Channel", "required": True},
        {"name": "account_id", "label": "Channel ID", "placeholder": "UC...", "required": False},
    ],
    "linkedin": [
        {"name": "account_name", "label": "Profile Name", "placeholder": "John Doe", "required": True},
        {"name": "account_id", "label": "Profile URN", "placeholder": "urn:li:person:...", "required": False},
    ],
    "twitter": [
        {"name": "account_name", "label": "Handle", "placeholder": "@yourhandle", "required": True},
        {"name": "account_id", "label": "User ID", "placeholder": "Numeric user ID", "required": False},
    ],
    "instagram": [
        {"name": "account_name", "label": "Username", "placeholder": "@yourusername", "required": True},
        {"name": "account_id", "label": "Business Account ID", "placeholder": "Facebook Page ID", "required": False},
    ],
    "tiktok": [
        {"name": "account_name", "label": "Username", "placeholder": "@yourusername", "required": True},
        {"name": "account_id", "label": "User ID", "placeholder": "Numeric user ID", "required": False},
    ],
    "facebook": [
        {"name": "account_name", "label": "Page Name", "placeholder": "Your Page Name", "required": True},
        {"name": "account_id", "label": "Page ID", "placeholder": "Numeric page ID", "required": False},
    ],
}


@login_required
def integration_list(request):
    """Show connected platform accounts with status."""
    connections = PlatformConnection.objects.filter(user=request.user).order_by("-connected_at")

    # Determine which platforms are available to connect
    connected_platforms = set(
        PlatformConnection.objects.filter(user=request.user, is_active=True)
        .values_list("platform", flat=True)
    )
    available_platforms = [
        {"key": k, "name": PLATFORM_DISPLAY_NAMES[k]}
        for k in PLATFORM_ADAPTERS
        if k not in connected_platforms
    ]

    return render(request, "integrations/list.html", {
        "connections": connections,
        "available_platforms": available_platforms,
    })


@login_required
def connect_platform(request, platform):
    """Generic connect flow for any platform. Simulates OAuth2."""
    if platform not in PLATFORM_ADAPTERS:
        messages.error(request, f"Unknown platform: {platform}")
        return redirect("integration_list")

    display_name = PLATFORM_DISPLAY_NAMES.get(platform, platform.title())
    form_fields = PLATFORM_FORM_FIELDS.get(platform, [
        {"name": "account_name", "label": "Account Name", "placeholder": "Your account", "required": True},
        {"name": "account_id", "label": "Account ID", "placeholder": "Account identifier", "required": False},
    ])

    if request.method == "POST":
        account_name = request.POST.get("account_name", "").strip()
        account_id = request.POST.get("account_id", "").strip()

        if not account_name:
            messages.error(request, f"{form_fields[0]['label']} is required.")
            return render(request, "integrations/connect.html", {
                "platform": platform,
                "display_name": display_name,
                "form_fields": form_fields,
            })

        # Check for existing connection
        if PlatformConnection.objects.filter(user=request.user, platform=platform, is_active=True).exists():
            messages.warning(request, f"{display_name} is already connected. Disconnect first to reconnect.")
            return redirect("integration_list")

        # Store simulated OAuth token in Scoped vault
        principal_id = _get_principal_id(request.user)
        secret_ref_id = ""
        if principal_id:
            try:
                svc = get_services()
                vault = svc["vault"]
                token_data = json.dumps({
                    "access_token": f"sim_{platform}_{account_id or account_name}",
                    "refresh_token": f"ref_{platform}_{account_id or account_name}",
                    "token_type": "Bearer",
                    "expires_in": 3600,
                })
                secret = vault.create_secret(
                    name=f"{platform}_oauth_{request.user.username}",
                    plaintext_value=token_data,
                    owner_id=principal_id,
                    classification="credential",
                )
                secret_ref_id = secret.id
            except Exception:
                pass

        # Delete inactive connection if re-connecting
        PlatformConnection.objects.filter(
            user=request.user, platform=platform, is_active=False
        ).delete()

        PlatformConnection.objects.create(
            user=request.user,
            platform=platform,
            account_name=account_name,
            account_id=account_id or account_name,
            secret_ref_id=secret_ref_id,
        )
        messages.success(request, f"{display_name} connected successfully.")
        return redirect("integration_list")

    return render(request, "integrations/connect.html", {
        "platform": platform,
        "display_name": display_name,
        "form_fields": form_fields,
    })


# Keep legacy views as redirects
@login_required
def connect_youtube(request):
    return connect_platform(request, "youtube")


@login_required
def connect_linkedin(request):
    return connect_platform(request, "linkedin")


@login_required
def disconnect(request, pk):
    """Deactivate a platform connection."""
    if request.method != "POST":
        return redirect("integration_list")

    connection = get_object_or_404(PlatformConnection, pk=pk, user=request.user)
    connection.is_active = False
    connection.save()
    messages.success(request, f"{connection.get_platform_display()} disconnected.")
    return redirect("integration_list")


@login_required
def test_connection(request, pk):
    """Test if a platform connection is recorded. Real API validation pending."""
    if request.method != "POST":
        return redirect("integration_list")

    connection = get_object_or_404(PlatformConnection, pk=pk, user=request.user)

    if not connection.is_active:
        messages.error(request, f"{connection.get_platform_display()} is disconnected.")
        return redirect("integration_list")

    messages.info(
        request,
        f"{connection.get_platform_display()} connection is saved. "
        f"Real API validation will be available once platform API credentials are configured.",
    )
    return redirect("integration_list")
