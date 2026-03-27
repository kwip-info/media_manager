"""Tests for platform connections — connect, disconnect, test."""

import pytest
from django.urls import reverse


@pytest.mark.django_db
class TestConnectionList:
    def test_requires_login(self, client):
        resp = client.get("/integrations/")
        assert resp.status_code == 302

    def test_shows_empty_state(self, auth_client):
        resp = auth_client.get("/integrations/")
        assert resp.status_code == 200
        assert b"No connected accounts" in resp.content

    def test_shows_available_platforms(self, auth_client):
        resp = auth_client.get("/integrations/")
        assert resp.status_code == 200
        assert b"Connect" in resp.content


@pytest.mark.django_db
class TestConnectPlatform:
    def test_connect_form_loads(self, auth_client):
        resp = auth_client.get("/integrations/youtube/connect/")
        assert resp.status_code == 200
        assert b"YouTube" in resp.content

    def test_connect_twitter(self, auth_client):
        resp = auth_client.get("/integrations/twitter/connect/")
        assert resp.status_code == 200
        assert b"Twitter" in resp.content

    def test_connect_unknown_platform_redirects(self, auth_client):
        resp = auth_client.get("/integrations/myspace/connect/")
        assert resp.status_code == 302

    def test_submit_connection(self, auth_client):
        resp = auth_client.post("/integrations/youtube/connect/", {
            "account_name": "My Channel",
            "account_id": "UC12345",
        })
        assert resp.status_code == 302

        # Verify it appears in the list
        resp = auth_client.get("/integrations/")
        assert b"My Channel" in resp.content

    def test_cannot_connect_duplicate(self, auth_client):
        auth_client.post("/integrations/youtube/connect/", {
            "account_name": "Channel 1",
        })
        resp = auth_client.post("/integrations/youtube/connect/", {
            "account_name": "Channel 2",
        })
        assert resp.status_code == 302  # Redirect with warning

    def test_required_field_validation(self, auth_client):
        resp = auth_client.post("/integrations/youtube/connect/", {
            "account_name": "",
        })
        assert resp.status_code == 200  # Re-renders form


@pytest.mark.django_db
class TestDisconnect:
    def test_disconnect(self, auth_client):
        auth_client.post("/integrations/youtube/connect/", {
            "account_name": "My Channel",
        })
        from integrations.models import PlatformConnection
        conn = PlatformConnection.objects.first()
        resp = auth_client.post(f"/integrations/{conn.pk}/disconnect/")
        assert resp.status_code == 302
        conn.refresh_from_db()
        assert conn.is_active is False


@pytest.mark.django_db
class TestTestConnection:
    def test_test_active_connection(self, auth_client):
        auth_client.post("/integrations/youtube/connect/", {
            "account_name": "My Channel",
        })
        from integrations.models import PlatformConnection
        conn = PlatformConnection.objects.first()
        resp = auth_client.post(f"/integrations/{conn.pk}/test/")
        assert resp.status_code == 302
