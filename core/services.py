"""Scoped service registry — singleton access to all framework services.

Every view imports get_services() to access the full Scoped stack.
This extends the base build_services() with all layers and extensions
needed for media management: objects, tenancy, rules, audit, temporal,
flow, secrets, integrations, events, notifications, scheduling,
contracts, config, and search.
"""

from __future__ import annotations

from typing import Any

_services: dict[str, Any] | None = None


def get_services() -> dict[str, Any]:
    """Return the singleton service registry.

    Lazily initializes on first call. All Scoped services are created from
    the Django backend and cached for the process lifetime.
    """
    global _services
    if _services is not None:
        return _services

    from scoped.contrib._base import build_services
    from scoped.contrib.django import get_backend

    backend = get_backend()

    # Base services: backend, principals, registry, manager, scopes,
    # projections, audit_writer, audit_query, rules, rule_engine, health
    svc = build_services(backend)

    # Layer 4: Visibility engine
    from scoped.tenancy.engine import VisibilityEngine

    svc["visibility"] = VisibilityEngine(backend)

    # Layer 7: Temporal — point-in-time reconstruction and rollback
    from scoped.temporal.reconstruction import StateReconstructor
    from scoped.temporal.rollback import RollbackExecutor

    svc["reconstructor"] = StateReconstructor(backend)
    svc["rollback"] = RollbackExecutor(
        backend, audit_writer=svc["audit_writer"]
    )

    # Layer 9: Flow — pipelines and promotions for content workflows
    from scoped.flow.pipeline import PipelineManager
    from scoped.flow.promotion import PromotionManager

    svc["pipelines"] = PipelineManager(
        backend, audit_writer=svc["audit_writer"]
    )
    svc["promotions"] = PromotionManager(
        backend, audit_writer=svc["audit_writer"]
    )

    # Layer 11: Secrets — encrypted vault for API keys, tokens, etc.
    from scoped.secrets.backend import InMemoryBackend as SecretMemBackend
    from scoped.secrets.vault import SecretVault

    svc["vault"] = SecretVault(
        backend,
        SecretMemBackend(),
        object_manager=svc["manager"],
        audit_writer=svc["audit_writer"],
    )

    # Layer 12: Integrations — plugin lifecycle and integration connectors
    from scoped.integrations.connectors import IntegrationManager
    from scoped.integrations.lifecycle import PluginLifecycleManager

    svc["plugins"] = PluginLifecycleManager(
        backend, audit_writer=svc["audit_writer"]
    )
    svc["integrations_mgr"] = IntegrationManager(
        backend, audit_writer=svc["audit_writer"]
    )

    # Layer 14: Events — async event bus and subscriptions
    from scoped.events.bus import EventBus
    from scoped.events.subscriptions import SubscriptionManager

    svc["events"] = EventBus(backend)
    svc["subscriptions"] = SubscriptionManager(backend)

    # Layer 15: Notifications — principal-targeted messages
    from scoped.notifications.engine import NotificationEngine

    svc["notifications"] = NotificationEngine(backend)

    # Layer 16: Scheduling — recurring jobs and queue
    from scoped.scheduling.queue import JobQueue
    from scoped.scheduling.scheduler import Scheduler

    svc["scheduler"] = Scheduler(backend)
    svc["job_queue"] = JobQueue(backend)

    # Extension A2: Contracts — schema validation for object types
    from scoped.registry.contracts import ContractStore

    svc["contracts"] = ContractStore(backend, audit_writer=svc["audit_writer"])

    # Extension A5: Config hierarchy — scoped configuration resolution
    from scoped.tenancy.config import ConfigResolver

    svc["config"] = ConfigResolver(backend)

    # Extension A4: Blobs — binary object storage
    from scoped.objects.blobs import BlobManager
    from scoped.storage.blobs import LocalBlobBackend

    import os
    from django.conf import settings as django_settings

    blob_dir = os.path.join(django_settings.MEDIA_ROOT, "blobs")
    os.makedirs(blob_dir, exist_ok=True)
    blob_backend = LocalBlobBackend(root_dir=blob_dir)
    svc["blobs"] = BlobManager(backend, blob_backend, audit_writer=svc["audit_writer"])

    # Extension A6: Search — full-text search index
    from scoped.objects.search import SearchIndex

    svc["search"] = SearchIndex(backend)

    _services = svc
    return svc


def reset_services():
    """Reset the service cache.

    Used by management commands (e.g., seed_demo) and tests to force
    re-initialization of all Scoped services.
    """
    global _services
    _services = None
