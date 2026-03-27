"""Account views — signup, login, logout, profile."""

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from core.models import UserPrincipalMapping
from core.services import get_services

from .forms import LoginForm, ProfileForm, SignupForm


def signup(request):
    """Create a new user, Scoped principal, and mapping, then auto-login."""
    if request.user.is_authenticated:
        return redirect("/")

    if request.method == "POST":
        form = SignupForm(request.POST)
        if form.is_valid():
            user = form.save()

            # Create a Scoped principal for this user
            svc = get_services()
            display_name = user.get_full_name() or user.username
            principal = svc["principals"].create_principal(
                kind="user", display_name=display_name
            )

            # Link the Django user to the Scoped principal
            UserPrincipalMapping.objects.create(
                user=user, principal_id=principal.id
            )

            login(request, user)
            return redirect("/")
    else:
        form = SignupForm()

    return render(request, "accounts/signup.html", {"form": form})


def login_view(request):
    """Authenticate and log in an existing user."""
    if request.user.is_authenticated:
        return redirect("/")

    if request.method == "POST":
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            user = authenticate(
                request,
                username=form.cleaned_data["username"],
                password=form.cleaned_data["password"],
            )
            if user is not None:
                login(request, user)
                next_url = request.GET.get("next", "/")
                return redirect(next_url)
    else:
        form = LoginForm()

    return render(request, "accounts/login.html", {"form": form})


def logout_view(request):
    """Log out the current user (POST only)."""
    if request.method == "POST":
        logout(request)
    return redirect("/login/")


@login_required
def profile_view(request):
    """View and edit the current user's profile."""
    if request.method == "POST":
        form = ProfileForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Profile updated successfully.")
            return redirect("profile")
    else:
        form = ProfileForm(instance=request.user)

    return render(request, "accounts/profile.html", {"form": form})
