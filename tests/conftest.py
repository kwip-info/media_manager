"""Shared test fixtures for the kwip.tech test suite.

Provides Django test client, authenticated users, Scoped backend with
principal mappings, and common helpers.
"""

import pytest
from django.test import Client

from core.services import get_services, reset_services


@pytest.fixture(autouse=True)
def _reset_scoped_services(db):
    """Reset Scoped service cache and initialize backend tables for each test."""
    reset_services()

    # Initialize Scoped tables in the test database
    from scoped.contrib.django import get_backend
    backend = get_backend()
    backend.initialize()

    yield
    reset_services()


@pytest.fixture
def client():
    return Client()


@pytest.fixture
def user(db):
    """Create a Django user with a Scoped principal mapping."""
    from django.contrib.auth.models import User

    user = User.objects.create_user(
        username="testuser",
        email="test@kwip.tech",
        password="testpass123",
    )
    _ensure_principal_mapping(user)
    return user


@pytest.fixture
def staff_user(db):
    """Create a Django staff user with a Scoped principal mapping."""
    from django.contrib.auth.models import User

    user = User.objects.create_user(
        username="staffuser",
        email="staff@kwip.tech",
        password="staffpass123",
        is_staff=True,
    )
    _ensure_principal_mapping(user)
    return user


@pytest.fixture
def second_user(db):
    """A second user for testing visibility and access control."""
    from django.contrib.auth.models import User

    user = User.objects.create_user(
        username="otheruser",
        email="other@kwip.tech",
        password="otherpass123",
    )
    _ensure_principal_mapping(user)
    return user


@pytest.fixture
def auth_client(client, user):
    """A logged-in test client."""
    client.login(username="testuser", password="testpass123")
    return client


@pytest.fixture
def staff_client(client, staff_user):
    """A logged-in staff test client."""
    client.login(username="staffuser", password="staffpass123")
    return client


@pytest.fixture
def scoped_backend(user):
    """Return the initialized Scoped backend."""
    svc = get_services()
    return svc["backend"]


@pytest.fixture
def principal_id(user):
    """Return the Scoped principal ID for the test user."""
    from core.models import UserPrincipalMapping
    mapping = UserPrincipalMapping.objects.get(user=user)
    return mapping.principal_id


def _ensure_principal_mapping(user):
    """Create a Scoped principal and Django mapping for a user.

    This mirrors what the signup flow does.
    """
    from core.models import UserPrincipalMapping

    if UserPrincipalMapping.objects.filter(user=user).exists():
        return

    svc = get_services()
    principals = svc["principals"]

    from scoped.identity.context import ScopedContext

    # Create a system principal for bootstrapping
    system = principals.create_principal(kind="system", display_name="system")

    with ScopedContext(principal=system):
        principal = principals.create_principal(
            kind="user", display_name=user.username
        )

    UserPrincipalMapping.objects.create(user=user, principal_id=principal.id)
