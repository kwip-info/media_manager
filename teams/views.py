"""Views for team creation, member management, invites, and settings."""

from __future__ import annotations

import secrets as secrets_mod

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from core.models import TeamInvite, UserPrincipalMapping
from core.services import get_services

from .forms import CreateTeamForm, InviteForm, TeamSettingsForm


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _get_principal_id(user):
    """Resolve the Scoped principal_id for a Django user."""
    mapping = UserPrincipalMapping.objects.get(user=user)
    return mapping.principal_id


def _get_current_team(principal_id):
    """Return (team_id, team_name) for the user's primary scope, or (None, None)."""
    svc = get_services()
    backend = svc["backend"]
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
        (principal_id,),
    )
    if rows:
        return rows[0]["id"], rows[0]["name"]
    return None, None


def _get_member_role(team_id, principal_id):
    """Return the role string for a member in a scope, or None."""
    svc = get_services()
    backend = svc["backend"]
    row = backend.fetch_one(
        "SELECT role FROM scope_memberships WHERE scope_id = ? AND principal_id = ?",
        (team_id, principal_id),
    )
    return row["role"] if row else None


def _is_admin_or_owner(role):
    """Check whether a role string represents admin or owner level."""
    return role in ("OWNER", "ADMIN", "owner", "admin")


# ---------------------------------------------------------------------------
# Views
# ---------------------------------------------------------------------------


@login_required
def create_team(request):
    """Create a new team (Scoped scope)."""
    if request.method == "POST":
        form = CreateTeamForm(request.POST)
        if form.is_valid():
            principal_id = _get_principal_id(request.user)
            svc = get_services()
            scope = svc["scopes"].create_scope(
                name=form.cleaned_data["name"],
                owner_id=principal_id,
            )
            messages.success(request, f'Team "{scope.name}" created.')
            return redirect("team_members")
    else:
        form = CreateTeamForm()

    return render(request, "teams/create.html", {"form": form})


@login_required
def members(request):
    """Show team members, pending invites, and handle the invite form."""
    principal_id = _get_principal_id(request.user)
    team_id, team_name = _get_current_team(principal_id)

    if not team_id:
        return redirect("team_create")

    svc = get_services()
    backend = svc["backend"]

    my_role = _get_member_role(team_id, principal_id)
    is_privileged = _is_admin_or_owner(my_role)

    # Handle invite submission
    if request.method == "POST" and is_privileged:
        invite_form = InviteForm(request.POST)
        if invite_form.is_valid():
            token = secrets_mod.token_urlsafe(32)
            TeamInvite.objects.create(
                email=invite_form.cleaned_data["email"],
                scope_id=team_id,
                role=invite_form.cleaned_data["role"],
                invited_by=request.user,
                token=token,
            )
            messages.success(
                request,
                f'Invite sent to {invite_form.cleaned_data["email"]}.',
            )
            return redirect("team_members")
    else:
        invite_form = InviteForm()

    # Fetch members with display names
    rows = backend.fetch_all(
        """
        SELECT sm.principal_id, sm.role, sm.granted_at,
               p.display_name
        FROM scope_memberships sm
        JOIN principals p ON p.id = sm.principal_id
        WHERE sm.scope_id = ?
        ORDER BY sm.granted_at ASC
        """,
        (team_id,),
    )

    # Also fetch the scope owner_id to mark the owner correctly
    scope_row = backend.fetch_one(
        "SELECT owner_id FROM scopes WHERE id = ?", (team_id,)
    )
    owner_id = scope_row["owner_id"] if scope_row else None

    team_members = []
    for row in rows:
        team_members.append(
            {
                "principal_id": row["principal_id"],
                "display_name": row["display_name"],
                "role": row["role"],
                "granted_at": row["granted_at"],
                "is_owner": row["principal_id"] == owner_id,
            }
        )

    # Pending invites
    pending_invites = TeamInvite.objects.filter(
        scope_id=team_id, accepted=False
    ).order_by("-created_at")

    return render(
        request,
        "teams/members.html",
        {
            "team_name": team_name,
            "team_id": team_id,
            "members": team_members,
            "pending_invites": pending_invites,
            "invite_form": invite_form,
            "is_privileged": is_privileged,
        },
    )


@login_required
def settings(request):
    """Team settings — rename team. Owner/admin only."""
    principal_id = _get_principal_id(request.user)
    team_id, team_name = _get_current_team(principal_id)

    if not team_id:
        return redirect("team_create")

    my_role = _get_member_role(team_id, principal_id)
    if not _is_admin_or_owner(my_role):
        messages.error(request, "You don't have permission to edit team settings.")
        return redirect("team_members")

    svc = get_services()
    backend = svc["backend"]

    if request.method == "POST":
        form = TeamSettingsForm(request.POST)
        if form.is_valid():
            new_name = form.cleaned_data["name"]
            with backend.transaction() as tx:
                tx.execute(
                    "UPDATE scopes SET name = ? WHERE id = ?",
                    (new_name, team_id),
                )
                tx.commit()
            messages.success(request, "Team settings saved.")
            return redirect("team_settings")
    else:
        form = TeamSettingsForm(initial={"name": team_name})

    return render(
        request,
        "teams/settings.html",
        {
            "form": form,
            "team_name": team_name,
        },
    )


@login_required
def accept_invite(request, token):
    """Accept a team invitation via unique token."""
    from scoped.tenancy.models import ScopeRole

    role_map = {
        "viewer": ScopeRole.VIEWER,
        "editor": ScopeRole.EDITOR,
        "admin": ScopeRole.ADMIN,
    }

    try:
        invite = TeamInvite.objects.get(token=token, accepted=False)
    except TeamInvite.DoesNotExist:
        messages.error(request, "This invite is invalid or has already been used.")
        return redirect("team_members")

    principal_id = _get_principal_id(request.user)
    svc = get_services()
    scoped_role = role_map.get(invite.role, ScopeRole.VIEWER)

    svc["scopes"].add_member(
        scope_id=invite.scope_id,
        principal_id=principal_id,
        role=scoped_role,
        granted_by=UserPrincipalMapping.objects.get(user=invite.invited_by).principal_id,
    )

    invite.accepted = True
    invite.save()

    messages.success(request, "You have joined the team.")
    return redirect("team_members")


@login_required
def remove_member(request):
    """Remove a member from the team. Owner/admin only. Cannot remove the owner."""
    if request.method != "POST":
        return redirect("team_members")

    principal_id = _get_principal_id(request.user)
    team_id, _ = _get_current_team(principal_id)

    if not team_id:
        return redirect("team_create")

    my_role = _get_member_role(team_id, principal_id)
    if not _is_admin_or_owner(my_role):
        messages.error(request, "You don't have permission to remove members.")
        return redirect("team_members")

    target_principal_id = request.POST.get("principal_id")
    if not target_principal_id:
        return redirect("team_members")

    # Don't allow removing the owner
    svc = get_services()
    backend = svc["backend"]
    scope_row = backend.fetch_one(
        "SELECT owner_id FROM scopes WHERE id = ?", (team_id,)
    )
    if scope_row and scope_row["owner_id"] == target_principal_id:
        messages.error(request, "The team owner cannot be removed.")
        return redirect("team_members")

    with backend.transaction() as tx:
        tx.execute(
            "DELETE FROM scope_memberships WHERE scope_id = ? AND principal_id = ?",
            (team_id, target_principal_id),
        )
        tx.commit()

    messages.success(request, "Member removed.")
    return redirect("team_members")
