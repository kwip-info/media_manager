"""Seed rich demo data so the app looks alive out of the box."""
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Create demo users, team, content, and audit entries. Idempotent."

    def handle(self, *args, **options):
        from django.contrib.auth.models import User

        from core.models import UserPrincipalMapping
        from core.services import get_services
        from scoped.tenancy.models import ScopeRole
        from scoped.types import ActionType

        svc = get_services()
        backend = svc["backend"]
        principals = svc["principals"]
        manager = svc["manager"]
        scopes = svc["scopes"]
        projections = svc["projections"]
        pipelines = svc["pipelines"]
        search = svc["search"]
        audit_writer = svc["audit_writer"]

        # ------------------------------------------------------------------
        # Guard: skip if demo data already exists
        # ------------------------------------------------------------------
        if User.objects.filter(username="alice").exists():
            self.stdout.write(self.style.WARNING("Demo data already exists. Skipping."))
            return

        # ------------------------------------------------------------------
        # 1. Create demo users + principals
        # ------------------------------------------------------------------
        demo_users = [
            {"username": "alice", "email": "alice@example.com", "first": "Alice", "last": "Chen"},
            {"username": "bob", "email": "bob@example.com", "first": "Bob", "last": "Park"},
            {"username": "carol", "email": "carol@example.com", "first": "Carol", "last": "Davis"},
        ]

        principal_ids = {}
        for info in demo_users:
            user = User.objects.create_user(
                username=info["username"],
                email=info["email"],
                password="demo",
                first_name=info["first"],
                last_name=info["last"],
            )
            display = f"{info['first']} {info['last']}"
            principal = principals.create_principal(kind="user", display_name=display)
            UserPrincipalMapping.objects.create(user=user, principal_id=principal.id)
            principal_ids[info["username"]] = principal.id
            self.stdout.write(f"  Created user {info['username']} -> principal {principal.id[:8]}...")

        alice_id = principal_ids["alice"]
        bob_id = principal_ids["bob"]
        carol_id = principal_ids["carol"]

        # ------------------------------------------------------------------
        # 2. Create team "Acme Media"
        # ------------------------------------------------------------------
        scope = scopes.create_scope(name="Acme Media", owner_id=alice_id)
        scopes.add_member(scope.id, principal_id=bob_id, role=ScopeRole.EDITOR, granted_by=alice_id)
        scopes.add_member(scope.id, principal_id=carol_id, role=ScopeRole.VIEWER, granted_by=alice_id)
        self.stdout.write(f"  Created team 'Acme Media' ({scope.id[:8]}...)")

        # ------------------------------------------------------------------
        # 3. Ensure the content pipeline exists
        # ------------------------------------------------------------------
        pipeline_row = backend.fetch_one(
            "SELECT id FROM pipelines WHERE name = 'Content Pipeline' AND lifecycle = 'ACTIVE'", ()
        )
        if not pipeline_row:
            from django.core.management import call_command
            call_command("setup_pipeline")
            pipeline_row = backend.fetch_one(
                "SELECT id FROM pipelines WHERE name = 'Content Pipeline' AND lifecycle = 'ACTIVE'", ()
            )

        # Build stage lookup
        stages = {}
        if pipeline_row:
            stage_rows = backend.fetch_all(
                "SELECT id, name, ordinal FROM stages WHERE pipeline_id = ? ORDER BY ordinal",
                (pipeline_row["id"],),
            )
            stages = {s["name"]: s["id"] for s in stage_rows} if stage_rows else {}

        # ------------------------------------------------------------------
        # 4. Create 6 content items
        # ------------------------------------------------------------------
        content_items = [
            {
                "type": "youtube_video",
                "owner": "alice",
                "stage": "Draft",
                "data": {
                    "title": "How to Build a SaaS Product",
                    "description": "Step-by-step guide to building a SaaS product from scratch. "
                                   "Covers ideation, MVP, launch, and growth.",
                    "tags": ["saas", "startup", "tutorial"],
                },
            },
            {
                "type": "youtube_video",
                "owner": "bob",
                "stage": "In Review",
                "data": {
                    "title": "Podcast Ep 42: AI in Content",
                    "description": "We discuss how AI is transforming content creation, "
                                   "from scripting to editing to distribution.",
                    "tags": ["ai", "podcast", "content"],
                },
            },
            {
                "type": "youtube_video",
                "owner": "alice",
                "stage": "Approved",
                "data": {
                    "title": "Quick Tutorial: Python Decorators",
                    "description": "A concise walkthrough of Python decorators with practical examples.",
                    "tags": ["python", "tutorial", "programming"],
                },
            },
            {
                "type": "linkedin_post",
                "owner": "alice",
                "stage": "Published",
                "data": {
                    "title": "Excited to announce our new feature!",
                    "text": "Excited to announce our new feature! After months of work, "
                            "we're rolling out real-time collaboration. #product #launch",
                },
            },
            {
                "type": "linkedin_post",
                "owner": "bob",
                "stage": "Draft",
                "data": {
                    "title": "5 Tips for Remote Teams",
                    "text": "5 Tips for Remote Teams: 1) Over-communicate. 2) Async-first. "
                            "3) Document everything. 4) Virtual coffee chats. 5) Trust your people.",
                },
            },
            {
                "type": "generic_content",
                "owner": "alice",
                "stage": "Draft",
                "data": {
                    "title": "Q1 Content Calendar",
                    "description": "Planning doc for Q1 content across all platforms.",
                    "notes": "Needs input from marketing by end of week.",
                },
            },
        ]

        created_objects = []
        for item in content_items:
            owner_id = principal_ids[item["owner"]]
            obj, ver = manager.create(
                object_type=item["type"],
                owner_id=owner_id,
                data=item["data"],
                change_reason="Seeded demo data",
            )

            # Index for search
            try:
                search.index_object(
                    object_id=obj.id,
                    object_type=item["type"],
                    owner_id=owner_id,
                    data=item["data"],
                )
            except Exception:
                pass

            # Project into team scope
            try:
                projections.project(
                    scope_id=scope.id,
                    object_id=obj.id,
                    projected_by=owner_id,
                )
            except Exception:
                pass

            # Transition through pipeline stages up to the target stage
            if stages:
                stage_order = ["Draft", "In Review", "Approved", "Scheduled", "Published"]
                target_idx = stage_order.index(item["stage"]) if item["stage"] in stage_order else 0

                from_id = None
                for i in range(target_idx + 1):
                    stage_name = stage_order[i]
                    if stage_name in stages:
                        try:
                            pipelines.transition(
                                object_id=obj.id,
                                to_stage_id=stages[stage_name],
                                transitioned_by=owner_id,
                                from_stage_id=from_id,
                                reason=f"Seeded: {stage_name}",
                            )
                            from_id = stages[stage_name]
                        except Exception:
                            pass

            created_objects.append((obj, item))
            self.stdout.write(
                f"  Created {item['type']}: \"{item['data'].get('title', 'Untitled')}\" "
                f"[{item['stage']}]"
            )

        # ------------------------------------------------------------------
        # 5. Create audit entries
        # ------------------------------------------------------------------
        for obj, item in created_objects:
            owner_id = principal_ids[item["owner"]]
            try:
                audit_writer.record(
                    actor_id=owner_id,
                    action=ActionType.CREATE,
                    target_type=item["type"],
                    target_id=obj.id,
                )
            except Exception:
                pass

        # A few extra audit entries for variety
        try:
            audit_writer.record(
                actor_id=alice_id,
                action=ActionType.SHARE,
                target_type="scope",
                target_id=scope.id,
            )
        except Exception:
            pass

        try:
            audit_writer.record(
                actor_id=bob_id,
                action=ActionType.UPDATE,
                target_type=created_objects[1][0].object_type if len(created_objects) > 1 else "content",
                target_id=created_objects[1][0].id if len(created_objects) > 1 else "unknown",
            )
        except Exception:
            pass

        # ------------------------------------------------------------------
        # Summary
        # ------------------------------------------------------------------
        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("Demo data seeded successfully:"))
        self.stdout.write(f"  Users:   3 (alice / bob / carol, password: demo)")
        self.stdout.write(f"  Team:    Acme Media")
        self.stdout.write(f"  Content: {len(created_objects)} items")
        self.stdout.write(f"  Audit:   {len(created_objects) + 2} entries")
