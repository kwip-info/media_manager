"""REST API views for content, campaigns, search, and analytics."""

import json

from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.models import UserPrincipalMapping
from core.services import get_services

from .query_helpers import (
    fetch_object_with_latest_version,
    fetch_visible_objects_with_versions,
    get_content_title,
)
from .pipeline_helpers import get_current_stage_name
from .serializers import (
    ContentSerializer,
    ContentCreateSerializer,
    CampaignSerializer,
    CampaignCreateSerializer,
    AnalyticsSerializer,
    PlatformConnectionSerializer,
    PublishResultSerializer,
)


def _get_principal_id(user):
    try:
        mapping = UserPrincipalMapping.objects.get(user=user)
        return mapping.principal_id
    except UserPrincipalMapping.DoesNotExist:
        return None


# ---------------------------------------------------------------------------
# Content
# ---------------------------------------------------------------------------

@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def content_list_api(request):
    """List all visible content items, or create a new one."""
    principal_id = _get_principal_id(request.user)
    if not principal_id:
        return Response({"error": "No principal mapping"}, status=status.HTTP_403_FORBIDDEN)

    svc = get_services()
    backend = svc["backend"]

    if request.method == "GET":
        visibility = svc["visibility"]
        pipelines = svc["pipelines"]
        visible_ids = visibility.visible_object_ids(principal_id)

        type_filter = request.query_params.get("type")
        items = fetch_visible_objects_with_versions(
            backend, visible_ids, type_filter=type_filter
        )

        results = []
        for item in items:
            item["stage"] = get_current_stage_name(backend, pipelines, item["id"]) or ""
            results.append(item)

        serializer = ContentSerializer(results, many=True)
        return Response(serializer.data)

    # POST — create content
    serializer = ContentCreateSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    data = serializer.validated_data
    from scoped.identity.context import ScopedContext
    from scoped.identity.principal import PrincipalStore

    principals = svc["principals"]
    principal = principals.get_principal(principal_id)
    if not principal:
        return Response({"error": "Principal not found"}, status=status.HTTP_403_FORBIDDEN)

    with ScopedContext(principal=principal):
        manager = svc["manager"]
        obj, ver = manager.create(
            object_type=data.get("content_type", "generic_content"),
            owner_id=principal_id,
            data=data,
        )

    return Response({"id": obj.id, "created": True}, status=status.HTTP_201_CREATED)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def content_detail_api(request, object_id):
    """Retrieve a single content item."""
    svc = get_services()
    backend = svc["backend"]
    pipelines = svc["pipelines"]

    obj_row, data, ver = fetch_object_with_latest_version(backend, object_id)
    if not obj_row:
        return Response({"error": "Not found"}, status=status.HTTP_404_NOT_FOUND)

    result = {
        "id": obj_row["id"],
        "object_type": obj_row["object_type"],
        "owner_id": obj_row["owner_id"],
        "created_at": obj_row["created_at"],
        "data": data,
        "stage": get_current_stage_name(backend, pipelines, object_id) or "",
    }
    serializer = ContentSerializer(result)
    return Response(serializer.data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def content_search_api(request):
    """Search content by query, type, stage, tag, and date range."""
    principal_id = _get_principal_id(request.user)
    if not principal_id:
        return Response({"error": "No principal mapping"}, status=status.HTTP_403_FORBIDDEN)

    svc = get_services()
    backend = svc["backend"]
    search = svc["search"]
    visibility = svc["visibility"]
    pipelines = svc["pipelines"]

    q = request.query_params.get("q", "").strip()
    type_filter = request.query_params.get("type", "")
    tag_filter = request.query_params.get("tag", "")

    visible_ids = visibility.visible_object_ids(principal_id)

    results = []
    if q:
        try:
            search_results = search.search(q, limit=50)
            for sr in search_results:
                if sr.object_id in visible_ids:
                    obj_row, data, ver = fetch_object_with_latest_version(backend, sr.object_id)
                    if obj_row:
                        item = {
                            "id": obj_row["id"],
                            "object_type": obj_row["object_type"],
                            "owner_id": obj_row["owner_id"],
                            "created_at": obj_row["created_at"],
                            "data": data,
                            "stage": get_current_stage_name(backend, pipelines, sr.object_id) or "",
                        }
                        results.append(item)
        except Exception:
            pass

    if not q:
        items = fetch_visible_objects_with_versions(backend, visible_ids, type_filter=type_filter or None)
        for item in items:
            item["stage"] = get_current_stage_name(backend, pipelines, item["id"]) or ""
            results.append(item)

    # Apply filters
    if type_filter:
        results = [r for r in results if r.get("object_type") == type_filter or r.get("data", {}).get("content_type") == type_filter]
    if tag_filter:
        results = [r for r in results if tag_filter in r.get("data", {}).get("tags", [])]

    serializer = ContentSerializer(results, many=True)
    return Response(serializer.data)


# ---------------------------------------------------------------------------
# Campaigns
# ---------------------------------------------------------------------------

@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def campaign_list_api(request):
    """List all campaigns or create a new one."""
    principal_id = _get_principal_id(request.user)
    if not principal_id:
        return Response({"error": "No principal mapping"}, status=status.HTTP_403_FORBIDDEN)

    svc = get_services()
    backend = svc["backend"]

    if request.method == "GET":
        visibility = svc["visibility"]
        visible_ids = visibility.visible_object_ids(principal_id)

        rows = backend.fetch_all(
            """SELECT o.id, o.owner_id, o.created_at, ov.data_json
               FROM scoped_objects o
               JOIN object_versions ov ON o.id = ov.object_id
               WHERE o.object_type = 'campaign' AND o.lifecycle = 'ACTIVE'
               AND o.id IN ({})
               AND ov.version = (SELECT MAX(v2.version) FROM object_versions v2 WHERE v2.object_id = o.id)
               ORDER BY o.created_at DESC""".format(",".join("?" * len(visible_ids))),
            tuple(visible_ids),
        ) if visible_ids else []

        results = []
        for row in rows:
            data = json.loads(row["data_json"]) if row["data_json"] else {}
            results.append({
                "id": row["id"],
                "owner_id": row["owner_id"],
                "created_at": row["created_at"],
                "data": data,
                "content_count": 0,
            })

        serializer = CampaignSerializer(results, many=True)
        return Response(serializer.data)

    # POST — create campaign
    serializer = CampaignCreateSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    from scoped.identity.context import ScopedContext

    principal = svc["principals"].get_principal(principal_id)
    if not principal:
        return Response({"error": "Principal not found"}, status=status.HTTP_403_FORBIDDEN)

    with ScopedContext(principal=principal):
        obj, ver = svc["manager"].create(
            object_type="campaign",
            owner_id=principal_id,
            data=serializer.validated_data,
        )

    return Response({"id": obj.id, "created": True}, status=status.HTTP_201_CREATED)


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------

@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def content_analytics_api(request, object_id):
    """Get or refresh analytics for a content item."""
    principal_id = _get_principal_id(request.user)
    if not principal_id:
        return Response({"error": "No principal mapping"}, status=status.HTTP_403_FORBIDDEN)

    svc = get_services()
    backend = svc["backend"]

    from integrations.analytics import AnalyticsService
    from integrations.platforms.registry import PLATFORM_DISPLAY_NAMES

    analytics_svc = AnalyticsService(backend, svc["manager"], svc["audit_writer"])

    if request.method == "POST":
        from integrations.models import PlatformConnection
        connections = PlatformConnection.objects.filter(
            user=request.user, is_active=True
        )
        if not connections.exists():
            return Response(
                {"message": "No platforms connected. Connect a platform to pull analytics.", "results": []},
                status=status.HTTP_200_OK,
            )
        results = []
        for conn in connections:
            snap = analytics_svc.pull_analytics(
                object_id, conn.platform, {}, principal_id
            )
            if snap:
                results.append({
                    "platform": conn.platform,
                    "display_name": PLATFORM_DISPLAY_NAMES.get(conn.platform, conn.platform),
                    "metrics": snap.get("metrics", {}),
                    "pulled_at": snap.get("pulled_at", ""),
                })
        if not results:
            return Response(
                {"message": "No analytics data available yet. Platform API integrations are pending.", "results": []},
                status=status.HTTP_200_OK,
            )
        serializer = AnalyticsSerializer(results, many=True)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    # GET
    all_analytics = analytics_svc.get_all_analytics(object_id)
    by_platform = {}
    for snap in all_analytics:
        plat = snap.get("platform", "unknown")
        if plat not in by_platform:
            by_platform[plat] = snap

    results = []
    for plat, snap in by_platform.items():
        results.append({
            "platform": plat,
            "display_name": PLATFORM_DISPLAY_NAMES.get(plat, plat),
            "metrics": snap.get("metrics", {}),
            "pulled_at": snap.get("pulled_at", ""),
        })

    serializer = AnalyticsSerializer(results, many=True)
    return Response(serializer.data)


# ---------------------------------------------------------------------------
# Trends
# ---------------------------------------------------------------------------

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def trends_api(request):
    """Get trending topics, optionally filtered by platform."""
    from integrations.trends import TrendsService

    trends_svc = TrendsService()
    platform = request.query_params.get("platform")
    limit = int(request.query_params.get("limit", "10"))

    data = trends_svc.get_trends(platform=platform, limit=min(limit, 50))
    return Response(data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def suggested_hashtags_api(request):
    """Get suggested hashtags for a platform."""
    from integrations.trends import TrendsService

    platform = request.query_params.get("platform", "")
    if not platform:
        return Response({"error": "platform parameter required"}, status=status.HTTP_400_BAD_REQUEST)

    trends_svc = TrendsService()
    hashtags = trends_svc.get_suggested_hashtags(platform, limit=10)
    return Response({"platform": platform, "hashtags": hashtags})


# ---------------------------------------------------------------------------
# Integrations
# ---------------------------------------------------------------------------

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def connections_api(request):
    """List connected platform accounts."""
    from integrations.models import PlatformConnection

    connections = PlatformConnection.objects.filter(user=request.user).order_by("-connected_at")
    serializer = PlatformConnectionSerializer(connections, many=True)
    return Response(serializer.data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def publish_api(request, object_id):
    """Publish content to all connected platforms."""
    principal_id = _get_principal_id(request.user)
    if not principal_id:
        return Response({"error": "No principal mapping"}, status=status.HTTP_403_FORBIDDEN)

    svc = get_services()
    backend = svc["backend"]

    from integrations.models import PlatformConnection
    from publishing.publisher import publish_content

    connections = PlatformConnection.objects.filter(
        user=request.user, is_active=True
    )

    if not connections.exists():
        return Response({"error": "No connected platforms"}, status=status.HTTP_400_BAD_REQUEST)

    results = publish_content(backend, object_id, principal_id, connections)

    serializer = PublishResultSerializer(results, many=True)
    return Response(serializer.data)
