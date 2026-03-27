"""Bridge between Django auth users and Scoped principals, plus team invitations."""

from django.conf import settings
from django.db import models


class UserPrincipalMapping(models.Model):
    """Maps a Django User to a Scoped Principal ID.

    Scoped has its own principal system (generic, not tied to Django auth).
    This bridge table lets the middleware resolve request.user -> Principal.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="scoped_mapping",
    )
    principal_id = models.CharField(max_length=64, unique=True)

    class Meta:
        db_table = "core_user_principal_mapping"

    def __str__(self):
        return f"{self.user.username} -> {self.principal_id}"


class TeamInvite(models.Model):
    """Pending invitation to join a Scoped scope (team).

    When accepted, the invited user is added as a member of the scope
    with the specified role via ScopeLifecycle.add_member().
    """

    email = models.EmailField()
    scope_id = models.CharField(max_length=64)  # Scoped scope ID
    role = models.CharField(max_length=20, default="editor")  # viewer/editor/admin
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
    )
    token = models.CharField(max_length=64, unique=True)  # Invite token
    accepted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "core_team_invite"

    def __str__(self):
        status = "accepted" if self.accepted else "pending"
        return f"Invite {self.email} to scope {self.scope_id[:8]}... ({status})"
