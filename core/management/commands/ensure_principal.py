"""Create a Scoped principal mapping for any Django user that lacks one."""

from django.core.management.base import BaseCommand
from django.contrib.auth.models import User

from core.models import UserPrincipalMapping
from core.services import get_services


class Command(BaseCommand):
    help = "Ensure all Django users have a Scoped principal mapping."

    def add_arguments(self, parser):
        parser.add_argument(
            "--username",
            help="Only fix this specific user (default: all users)",
        )

    def handle(self, *args, **options):
        svc = get_services()
        principals = svc["principals"]

        if options["username"]:
            users = User.objects.filter(username=options["username"])
        else:
            users = User.objects.all()

        created = 0
        for user in users:
            if UserPrincipalMapping.objects.filter(user=user).exists():
                continue

            display_name = user.get_full_name() or user.username
            principal = principals.create_principal(
                kind="user", display_name=display_name
            )
            UserPrincipalMapping.objects.create(
                user=user, principal_id=principal.id
            )
            created += 1
            self.stdout.write(f"Created principal for {user.username}")

        if created:
            self.stdout.write(self.style.SUCCESS(f"Created {created} principal mapping(s)."))
        else:
            self.stdout.write("All users already have principal mappings.")
