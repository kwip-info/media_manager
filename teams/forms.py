"""Forms for team creation, invitations, and settings."""

from django import forms


class CreateTeamForm(forms.Form):
    """Create a new team (Scoped scope)."""

    name = forms.CharField(
        max_length=100,
        widget=forms.TextInput(
            attrs={
                "class": (
                    "block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm "
                    "text-slate-900 placeholder-slate-400 focus:border-brand-500 "
                    "focus:outline-none focus:ring-1 focus:ring-brand-500"
                ),
                "placeholder": "e.g. Marketing Team",
            }
        ),
        label="Team name",
    )


class InviteForm(forms.Form):
    """Invite a member to the current team."""

    ROLE_CHOICES = [
        ("viewer", "Viewer"),
        ("editor", "Editor"),
        ("admin", "Admin"),
    ]

    email = forms.EmailField(
        widget=forms.EmailInput(
            attrs={
                "class": (
                    "block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm "
                    "text-slate-900 placeholder-slate-400 focus:border-brand-500 "
                    "focus:outline-none focus:ring-1 focus:ring-brand-500"
                ),
                "placeholder": "colleague@example.com",
            }
        ),
        label="Email address",
    )

    role = forms.ChoiceField(
        choices=ROLE_CHOICES,
        widget=forms.Select(
            attrs={
                "class": (
                    "block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm "
                    "text-slate-900 focus:border-brand-500 focus:outline-none "
                    "focus:ring-1 focus:ring-brand-500"
                ),
            }
        ),
        label="Role",
    )


class TeamSettingsForm(forms.Form):
    """Edit team settings."""

    name = forms.CharField(
        max_length=100,
        widget=forms.TextInput(
            attrs={
                "class": (
                    "block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm "
                    "text-slate-900 placeholder-slate-400 focus:border-brand-500 "
                    "focus:outline-none focus:ring-1 focus:ring-brand-500"
                ),
            }
        ),
        label="Team name",
    )
