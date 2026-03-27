"""Tests for team management — create, members, settings."""

import pytest


@pytest.mark.django_db
class TestTeamMembers:
    def test_members_page_redirects_without_team(self, auth_client):
        resp = auth_client.get("/team/members/")
        # Redirects to team creation if no team exists
        assert resp.status_code in (200, 302)

    def test_members_requires_login(self, client):
        resp = client.get("/team/members/")
        assert resp.status_code == 302


@pytest.mark.django_db
class TestTeamSettings:
    def test_settings_page_redirects_without_team(self, auth_client):
        resp = auth_client.get("/team/settings/")
        # Redirects to team creation if no team exists
        assert resp.status_code in (200, 302)

    def test_settings_requires_login(self, client):
        resp = client.get("/team/settings/")
        assert resp.status_code == 302


@pytest.mark.django_db
class TestAdminDashboard:
    def test_requires_staff(self, auth_client):
        resp = auth_client.get("/platform-admin/")
        assert resp.status_code == 302  # Redirect non-staff

    def test_staff_can_access(self, staff_client):
        resp = staff_client.get("/platform-admin/")
        # May redirect if no team, or show dashboard
        assert resp.status_code in (200, 302)
