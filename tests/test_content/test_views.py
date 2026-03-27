"""Tests for content views — create, list, detail, search, pipeline."""

import pytest
from django.urls import reverse

from core.services import get_services
from scoped.identity.context import ScopedContext


@pytest.mark.django_db
class TestContentList:
    def test_requires_login(self, client):
        resp = client.get("/content/")
        assert resp.status_code == 302
        assert "/login/" in resp.url

    def test_empty_list(self, auth_client):
        resp = auth_client.get("/content/")
        assert resp.status_code == 200

    def test_shows_created_content(self, auth_client, principal_id):
        svc = get_services()
        principal = svc["principals"].get_principal(principal_id)
        with ScopedContext(principal=principal):
            svc["manager"].create(
                object_type="generic_content",
                owner_id=principal_id,
                data={"title": "Test Item", "content_type": "generic_content"},
            )
        resp = auth_client.get("/content/")
        assert resp.status_code == 200
        assert b"Test Item" in resp.content


@pytest.mark.django_db
class TestContentCreate:
    def test_get_form(self, auth_client):
        resp = auth_client.get("/content/create/")
        assert resp.status_code == 200

    def test_create_content(self, auth_client):
        resp = auth_client.post("/content/create/", {
            "title": "New Post",
            "description": "A description",
            "content_type": "generic_content",
            "body": "Hello world",
        })
        assert resp.status_code == 302

    def test_create_with_tags(self, auth_client):
        resp = auth_client.post("/content/create/", {
            "title": "Tagged Post",
            "content_type": "generic_content",
            "tags": "python, django, web",
        })
        assert resp.status_code == 302

    def test_create_with_due_date(self, auth_client):
        resp = auth_client.post("/content/create/", {
            "title": "Deadline Post",
            "content_type": "youtube_video",
            "due_date": "2026-04-15",
        })
        assert resp.status_code == 302


@pytest.mark.django_db
class TestContentDetail:
    def test_detail_page(self, auth_client, principal_id):
        svc = get_services()
        principal = svc["principals"].get_principal(principal_id)
        with ScopedContext(principal=principal):
            obj, _ = svc["manager"].create(
                object_type="generic_content",
                owner_id=principal_id,
                data={"title": "Detail Test"},
            )
        resp = auth_client.get(f"/content/{obj.id}/")
        assert resp.status_code == 200
        assert b"Detail Test" in resp.content

    def test_nonexistent_content_404(self, auth_client):
        resp = auth_client.get("/content/nonexistent-id/")
        assert resp.status_code == 404


@pytest.mark.django_db
class TestContentSearch:
    def test_search_page_loads(self, auth_client):
        resp = auth_client.get("/search/")
        assert resp.status_code == 200

    def test_search_with_query(self, auth_client):
        resp = auth_client.get("/search/?q=test")
        assert resp.status_code == 200

    def test_search_with_type_filter(self, auth_client):
        resp = auth_client.get("/search/?type=youtube_video")
        assert resp.status_code == 200


@pytest.mark.django_db
class TestPipeline:
    def test_submit_for_review(self, auth_client, principal_id):
        svc = get_services()
        principal = svc["principals"].get_principal(principal_id)
        with ScopedContext(principal=principal):
            obj, _ = svc["manager"].create(
                object_type="generic_content",
                owner_id=principal_id,
                data={"title": "Pipeline Test"},
            )
        resp = auth_client.post(f"/content/{obj.id}/", {
            "action": "submit_for_review",
        })
        assert resp.status_code == 302


@pytest.mark.django_db
class TestCampaigns:
    def test_campaign_list(self, auth_client):
        resp = auth_client.get("/campaigns/")
        assert resp.status_code == 200

    def test_campaign_create_form(self, auth_client):
        resp = auth_client.get("/campaigns/create/")
        assert resp.status_code == 200

    def test_campaign_create_post(self, auth_client):
        resp = auth_client.post("/campaigns/create/", {
            "name": "Summer Campaign",
            "goal": "Increase engagement",
            "deadline": "2026-06-01",
            "status": "active",
        })
        assert resp.status_code == 302


@pytest.mark.django_db
class TestDashboard:
    def test_dashboard_redirects_without_team(self, auth_client):
        resp = auth_client.get("/")
        # Redirects to team creation if no team exists
        assert resp.status_code in (200, 302)


@pytest.mark.django_db
class TestTrends:
    def test_trends_page(self, auth_client):
        resp = auth_client.get("/trends/")
        assert resp.status_code == 200
        assert b"Trends not yet available" in resp.content


@pytest.mark.django_db
class TestAnalytics:
    def test_analytics_page(self, auth_client, principal_id):
        svc = get_services()
        principal = svc["principals"].get_principal(principal_id)
        with ScopedContext(principal=principal):
            obj, _ = svc["manager"].create(
                object_type="generic_content",
                owner_id=principal_id,
                data={"title": "Analytics Test"},
            )
        resp = auth_client.get(f"/content/{obj.id}/analytics/")
        assert resp.status_code == 200
