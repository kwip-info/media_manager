"""Tests for authentication flows — signup, login, profile."""

import pytest
from django.contrib.auth.models import User


@pytest.mark.django_db
class TestSignup:
    def test_signup_page_loads(self, client):
        resp = client.get("/signup/")
        assert resp.status_code == 200

    def test_signup_creates_user(self, client):
        resp = client.post("/signup/", {
            "username": "newuser",
            "email": "new@kwip.tech",
            "password1": "SecurePass123!",
            "password2": "SecurePass123!",
        })
        assert resp.status_code == 302
        assert User.objects.filter(username="newuser").exists()

    def test_signup_creates_principal_mapping(self, client):
        from core.models import UserPrincipalMapping

        client.post("/signup/", {
            "username": "mappeduser",
            "email": "mapped@kwip.tech",
            "password1": "SecurePass123!",
            "password2": "SecurePass123!",
        })
        user = User.objects.get(username="mappeduser")
        assert UserPrincipalMapping.objects.filter(user=user).exists()


@pytest.mark.django_db
class TestLogin:
    def test_login_page_loads(self, client):
        resp = client.get("/login/")
        assert resp.status_code == 200

    def test_login_valid(self, client, user):
        resp = client.post("/login/", {
            "username": "testuser",
            "password": "testpass123",
        })
        assert resp.status_code == 302

    def test_login_invalid(self, client, user):
        resp = client.post("/login/", {
            "username": "testuser",
            "password": "wrongpass",
        })
        assert resp.status_code == 200  # Re-renders form


@pytest.mark.django_db
class TestProfile:
    def test_profile_requires_login(self, client):
        resp = client.get("/profile/")
        assert resp.status_code == 302

    def test_profile_loads(self, auth_client):
        resp = auth_client.get("/profile/")
        assert resp.status_code == 200


@pytest.mark.django_db
class TestLogout:
    def test_logout(self, auth_client):
        resp = auth_client.post("/logout/")
        assert resp.status_code == 302
