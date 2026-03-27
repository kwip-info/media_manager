"""Create the default content review pipeline."""
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Create the default content pipeline: Draft -> In Review -> Approved -> Scheduled -> Published"

    def handle(self, *args, **options):
        from core.services import get_services

        svc = get_services()
        backend = svc["backend"]
        pipelines = svc["pipelines"]

        # Check if pipeline already exists
        existing = backend.fetch_one(
            "SELECT id FROM pipelines WHERE name = ? AND lifecycle = 'ACTIVE'",
            ("Content Pipeline",),
        )
        if existing:
            self.stdout.write(self.style.WARNING("Content Pipeline already exists."))
            return

        # Need a system principal for creating pipeline
        from scoped.identity.principal import PrincipalStore

        principals = PrincipalStore(backend)

        # Check for existing system principal
        sys_row = backend.fetch_one(
            "SELECT id FROM principals WHERE display_name = 'system'", ()
        )
        if sys_row:
            system_id = sys_row["id"]
        else:
            system_p = principals.create_principal(kind="system", display_name="system")
            system_id = system_p.id

        pipeline = pipelines.create_pipeline(
            name="Content Pipeline",
            owner_id=system_id,
            description="Draft -> In Review -> Approved -> Scheduled -> Published",
        )

        stages = ["Draft", "In Review", "Approved", "Scheduled", "Published"]
        for i, name in enumerate(stages):
            pipelines.add_stage(pipeline.id, name=name, ordinal=i)

        self.stdout.write(
            self.style.SUCCESS(
                f"Created Content Pipeline with {len(stages)} stages."
            )
        )
