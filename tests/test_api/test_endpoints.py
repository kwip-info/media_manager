"""Tests for REST API endpoints."""

import json

import pytest
from django.test import Client

from core.services import get_services
from scoped.identity.context import ScopedContext


@pytest.mark.django_db
class TestContentAPI:
    def test_list_requires_auth(self, client):
        resp = client.get("/api/v1/content/")
        assert resp.status_code in (401, 403)

    def test_list_empty(self, auth_client):
        resp = auth_client.get("/api/v1/content/")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)

    def test_list_with_content(self, auth_client, principal_id):
        svc = get_services()
        principal = svc["principals"].get_principal(principal_id)
        with ScopedContext(principal=principal):
            svc["manager"].create(
                object_type="generic_content",
                owner_id=principal_id,
                data={"title": "API Test", "content_type": "generic_content"},
            )
        resp = auth_client.get("/api/v1/content/")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) >= 1

    def test_create_content(self, auth_client):
        resp = auth_client.post(
            "/api/v1/content/",
            data=json.dumps({"title": "API Created", "content_type": "generic_content"}),
            content_type="application/json",
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["created"] is True
        assert "id" in data

    def test_detail(self, auth_client, principal_id):
        svc = get_services()
        principal = svc["principals"].get_principal(principal_id)
        with ScopedContext(principal=principal):
            obj, _ = svc["manager"].create(
                object_type="generic_content",
                owner_id=principal_id,
                data={"title": "Detail API"},
            )
        resp = auth_client.get(f"/api/v1/content/{obj.id}/")
        assert resp.status_code == 200

    def test_detail_not_found(self, auth_client):
        resp = auth_client.get("/api/v1/content/nonexistent/")
        assert resp.status_code == 404


@pytest.mark.django_db
class TestSearchAPI:
    def test_search_no_query(self, auth_client):
        resp = auth_client.get("/api/v1/search/")
        assert resp.status_code == 200

    def test_search_with_query(self, auth_client):
        resp = auth_client.get("/api/v1/search/?q=test")
        assert resp.status_code == 200

    def test_search_with_type_filter(self, auth_client):
        resp = auth_client.get("/api/v1/search/?type=youtube_video")
        assert resp.status_code == 200


@pytest.mark.django_db
class TestCampaignAPI:
    def test_list_campaigns(self, auth_client):
        resp = auth_client.get("/api/v1/campaigns/")
        assert resp.status_code == 200

    def test_create_campaign(self, auth_client):
        resp = auth_client.post(
            "/api/v1/campaigns/",
            data=json.dumps({"name": "API Campaign", "goal": "Testing"}),
            content_type="application/json",
        )
        assert resp.status_code == 201


@pytest.mark.django_db
class TestTrendsAPI:
    def test_get_trends(self, auth_client):
        resp = auth_client.get("/api/v1/trends/")
        assert resp.status_code == 200
        data = resp.json()
        assert "trends" in data

    def test_get_trends_filtered(self, auth_client):
        resp = auth_client.get("/api/v1/trends/?platform=twitter")
        assert resp.status_code == 200
        data = resp.json()
        assert "twitter" in data["trends"]

    def test_hashtags_requires_platform(self, auth_client):
        resp = auth_client.get("/api/v1/hashtags/")
        assert resp.status_code == 400

    def test_hashtags_with_platform(self, auth_client):
        resp = auth_client.get("/api/v1/hashtags/?platform=instagram")
        assert resp.status_code == 200
        data = resp.json()
        assert "hashtags" in data


@pytest.mark.django_db
class TestConnectionsAPI:
    def test_list_connections(self, auth_client):
        resp = auth_client.get("/api/v1/connections/")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)


@pytest.mark.django_db
class TestAnalyticsAPI:
    def test_get_analytics(self, auth_client, principal_id):
        svc = get_services()
        principal = svc["principals"].get_principal(principal_id)
        with ScopedContext(principal=principal):
            obj, _ = svc["manager"].create(
                object_type="generic_content",
                owner_id=principal_id,
                data={"title": "Analytics API"},
            )
        resp = auth_client.get(f"/api/v1/content/{obj.id}/analytics/")
        assert resp.status_code == 200

    def test_refresh_analytics(self, auth_client, principal_id):
        svc = get_services()
        principal = svc["principals"].get_principal(principal_id)
        with ScopedContext(principal=principal):
            obj, _ = svc["manager"].create(
                object_type="generic_content",
                owner_id=principal_id,
                data={"title": "Refresh Test"},
            )
        resp = auth_client.post(f"/api/v1/content/{obj.id}/analytics/")
        assert resp.status_code == 201
