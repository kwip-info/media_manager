import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import render, redirect

from scoped.types import ActionType

from .pipeline_helpers import transition_to_stage, get_current_stage_name
from .query_helpers import (
    fetch_object_with_latest_version,
    fetch_visible_objects_with_versions,
    get_content_title,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

CONTENT_TYPES = (
    "youtube_video",
    "linkedin_post",
    "twitter_post",
    "instagram_post",
    "tiktok_video",
    "facebook_post",
    "generic_content",
)


def _get_principal_id(request):
    """Return the Scoped principal_id for the logged-in user, or None."""
    from core.models import UserPrincipalMapping

    try:
        mapping = UserPrincipalMapping.objects.get(user=request.user)
        return mapping.principal_id
    except UserPrincipalMapping.DoesNotExist:
        return None


def _get_team(backend, principal_id):
    """Return (team_id, team_name) for the principal's first active team."""
    try:
        rows = backend.fetch_all(
            "SELECT s.id, s.name FROM scopes s "
            "JOIN scope_memberships sm ON sm.scope_id = s.id "
            "WHERE sm.principal_id = ? AND s.lifecycle = 'ACTIVE' "
            "ORDER BY s.created_at ASC LIMIT 1",
            (principal_id,),
        )
    except Exception:
        rows = []
    if rows:
        return rows[0]["id"], rows[0]["name"]
    return None, None


TAG_FIELDS = ("tags", "hashtags")


def _fetch_tombstoned_objects(backend, principal_id, type_filter=None):
    """Fetch tombstoned objects owned by the principal."""
    type_clause = ""
    params = [principal_id]
    if type_filter:
        type_clause = "AND o.object_type = ? "
        params.append(type_filter)
    rows = backend.fetch_all(
        f"SELECT o.id, o.object_type, o.owner_id, o.created_at, o.lifecycle, "
        f"v.version, v.data_json, v.created_at as version_created_at "
        f"FROM scoped_objects o "
        f"JOIN object_versions v ON v.object_id = o.id "
        f"WHERE o.owner_id = ? AND o.lifecycle = 'ARCHIVED' "
        f"{type_clause}"
        f"AND v.version = ("
        f"  SELECT MAX(v2.version) FROM object_versions v2 WHERE v2.object_id = o.id"
        f") "
        f"ORDER BY o.created_at DESC",
        tuple(params),
    )
    objects = []
    for row in rows:
        try:
            data = json.loads(row["data_json"]) if row["data_json"] else {}
        except (json.JSONDecodeError, TypeError):
            data = {}
        objects.append({
            "id": row["id"],
            "object_type": row["object_type"],
            "owner_id": row["owner_id"],
            "created_at": row["created_at"],
            "lifecycle": row["lifecycle"],
            "version": row["version"],
            "data": data,
            "title": data.get("title") or data.get("text", "Untitled")[:60],
        })
    return objects


def _parse_form_data(post_data, exclude=("csrfmiddlewaretoken", "action")):
    """Parse POST form data into a dict, attempting JSON decode on values.

    Tag/hashtag fields are split on commas into lists.
    """
    data = {}
    for key in post_data:
        if key in exclude:
            continue
        value = post_data[key]
        # Handle tag-like fields: comma-separated → list
        if key in TAG_FIELDS and isinstance(value, str) and not value.startswith("["):
            data[key] = [t.strip().lstrip("#") for t in value.split(",") if t.strip()]
            continue
        try:
            data[key] = json.loads(value)
        except (json.JSONDecodeError, TypeError):
            data[key] = value
    return data


# ---------------------------------------------------------------------------
# dashboard
# ---------------------------------------------------------------------------

@login_required
def dashboard(request):
    """Dashboard -- landing page showing content stats and recent activity."""
    from core.services import get_services
    from core.models import UserPrincipalMapping

    try:
        mapping = UserPrincipalMapping.objects.get(user=request.user)
        principal_id = mapping.principal_id
    except UserPrincipalMapping.DoesNotExist:
        return redirect("team_create")

    svc = get_services()
    backend = svc["backend"]

    team_id, team_name = _get_team(backend, principal_id)
    if not team_id:
        return redirect("team_create")

    # Content stats
    try:
        owned_row = backend.fetch_one(
            "SELECT COUNT(*) as cnt FROM scoped_objects WHERE owner_id = ? AND lifecycle != 'ARCHIVED'",
            (principal_id,),
        )
        owned_count = owned_row["cnt"] if owned_row else 0
    except Exception:
        owned_count = 0

    try:
        proj_row = backend.fetch_one(
            "SELECT COUNT(DISTINCT p.object_id) as cnt FROM scope_projections p "
            "JOIN scoped_objects o ON o.id = p.object_id "
            "WHERE p.scope_id = ? AND p.lifecycle = 'ACTIVE' AND o.lifecycle != 'ARCHIVED'",
            (team_id,),
        )
        shared_count = proj_row["cnt"] if proj_row else 0
    except Exception:
        shared_count = 0

    # Recent audit entries
    try:
        recent_audit = backend.fetch_all(
            "SELECT * FROM audit_trail ORDER BY timestamp DESC LIMIT 10", ()
        )
    except Exception:
        recent_audit = []

    # Pipeline stage counts
    stage_counts = {}
    try:
        rows = backend.fetch_all(
            "SELECT s.name as stage, COUNT(DISTINCT st.object_id) as cnt "
            "FROM stage_transitions st "
            "JOIN stages s ON s.id = st.to_stage_id "
            "WHERE st.id IN ("
            "  SELECT MAX(id) FROM stage_transitions GROUP BY object_id"
            ") GROUP BY s.name",
            (),
        )
        stage_counts = {r["stage"]: r["cnt"] for r in rows} if rows else {}
    except Exception:
        pass

    # Member count
    try:
        mem_row = backend.fetch_one(
            "SELECT COUNT(*) as cnt FROM scope_memberships WHERE scope_id = ?",
            (team_id,),
        )
        member_count = mem_row["cnt"] if mem_row else 0
    except Exception:
        member_count = 0

    # Upcoming deadlines — content with due_date in the future or recently passed
    upcoming_deadlines = []
    try:
        from datetime import date
        visibility = svc["visibility"]
        visible_ids = visibility.visible_object_ids(principal_id)
        if visible_ids:
            items = fetch_visible_objects_with_versions(backend, visible_ids)
            today = date.today().isoformat()
            for item in items:
                due = item["data"].get("due_date")
                if due:
                    upcoming_deadlines.append({
                        "id": item["id"],
                        "title": item["title"],
                        "object_type": item["object_type"],
                        "due_date": due,
                        "is_overdue": due < today,
                    })
            upcoming_deadlines.sort(key=lambda x: x["due_date"])
            upcoming_deadlines = upcoming_deadlines[:5]
    except Exception:
        pass

    context = {
        "team_name": team_name,
        "owned_count": owned_count,
        "shared_count": shared_count,
        "recent_audit": recent_audit or [],
        "stage_counts": stage_counts,
        "member_count": member_count,
        "upcoming_deadlines": upcoming_deadlines,
    }

    return render(request, "dashboard/index.html", context)


# ---------------------------------------------------------------------------
# content_list
# ---------------------------------------------------------------------------

@login_required
def content_list(request):
    """List all content visible to the current user."""
    from core.services import get_services

    principal_id = _get_principal_id(request)
    if not principal_id:
        return redirect("team_create")

    svc = get_services()
    backend = svc["backend"]
    visibility = svc["visibility"]
    pipelines = svc["pipelines"]

    type_filter = request.GET.get("type", "")
    tag_filter = request.GET.get("tag", "")
    sort = request.GET.get("sort", "created")

    try:
        visible_ids = visibility.visible_object_ids(
            principal_id, object_type=type_filter or None
        )
    except Exception:
        visible_ids = []

    objects = fetch_visible_objects_with_versions(backend, visible_ids, sort=sort)

    # Also fetch user's own tombstoned items
    show_archived = request.GET.get("archived", "") == "1"
    tombstoned_objects = []
    if show_archived:
        try:
            tombstoned_objects = _fetch_tombstoned_objects(backend, principal_id, type_filter or None)
        except Exception:
            pass

    # Add pipeline stage and filter by tag
    filtered = []
    all_tags = set()
    for obj in objects:
        obj["is_tombstoned"] = False
        obj["stage_name"] = get_current_stage_name(backend, pipelines, obj["id"])
        obj["current_stage"] = obj["stage_name"]

        # Collect tags from this object
        obj_tags = obj["data"].get("tags", [])
        if isinstance(obj_tags, str):
            obj_tags = [t.strip() for t in obj_tags.split(",") if t.strip()]
        obj["tags"] = obj_tags
        all_tags.update(obj_tags)

        # Apply tag filter
        if tag_filter and tag_filter not in obj_tags:
            continue
        filtered.append(obj)

    # Append tombstoned items at the end
    for obj in tombstoned_objects:
        obj["is_tombstoned"] = True
        obj["stage_name"] = "Archived"
        obj["current_stage"] = "Archived"
        obj_tags = obj["data"].get("tags", [])
        if isinstance(obj_tags, str):
            obj_tags = [t.strip() for t in obj_tags.split(",") if t.strip()]
        obj["tags"] = obj_tags
        if tag_filter and tag_filter not in obj_tags:
            continue
        filtered.append(obj)

    context = {
        "content_items": filtered,
        "total_count": len(filtered),
        "active_type": type_filter,
        "type_filter": type_filter,
        "tag_filter": tag_filter,
        "all_tags": sorted(all_tags),
        "sort": sort,
        "content_types": CONTENT_TYPES,
        "show_archived": show_archived,
    }
    return render(request, "content/list.html", context)


# ---------------------------------------------------------------------------
# content_create
# ---------------------------------------------------------------------------

@login_required
def content_create(request):
    """Create a new content object."""
    from core.services import get_services

    principal_id = _get_principal_id(request)
    if not principal_id:
        return redirect("team_create")

    svc = get_services()
    backend = svc["backend"]
    manager = svc["manager"]
    search = svc["search"]
    projections = svc["projections"]
    blobs = svc["blobs"]
    audit_writer = svc["audit_writer"]

    if request.method == "POST":
        content_type = request.POST.get("content_type", "generic_content")
        if content_type not in CONTENT_TYPES:
            content_type = "generic_content"

        data = _parse_form_data(request.POST, exclude=("csrfmiddlewaretoken", "content_type"))

        try:
            obj, version = manager.create(
                object_type=content_type,
                owner_id=principal_id,
                data=data,
                change_reason="Created via web UI",
            )
        except Exception as e:
            messages.error(request, f"Failed to create content: {e}")
            return render(request, "content/create.html", {
                "content_types": CONTENT_TYPES,
                "content_type": content_type,
            })

        # Index for search
        try:
            search.index_object(
                object_id=obj.id, object_type=content_type,
                owner_id=principal_id, data=data,
            )
        except Exception:
            pass

        # Auto-project into team scope
        team_id, _ = _get_team(backend, principal_id)
        if team_id:
            try:
                projections.project(
                    scope_id=team_id, object_id=obj.id, projected_by=principal_id,
                )
            except Exception:
                pass

        # Handle file uploads
        for field_name, uploaded_file in request.FILES.items():
            try:
                file_data = uploaded_file.read()
                blobs.store(
                    data=file_data,
                    filename=uploaded_file.name,
                    content_type=uploaded_file.content_type or "application/octet-stream",
                    owner_id=principal_id,
                    object_id=obj.id,
                )
            except Exception:
                pass

        # Record audit
        try:
            audit_writer.record(
                actor_id=principal_id, action=ActionType.CREATE,
                target_type=content_type, target_id=obj.id,
            )
        except Exception:
            pass

        messages.success(request, "Content created successfully.")
        return redirect("content_detail", object_id=obj.id)

    # GET -- show creation form
    content_type = request.GET.get("type", "")
    if content_type and content_type not in CONTENT_TYPES:
        content_type = ""

    # Fetch available campaigns for the campaign dropdown
    available_campaigns = []
    if content_type:
        try:
            visible_camp_ids = svc["visibility"].visible_object_ids(
                principal_id, object_type="campaign"
            )
            campaigns = fetch_visible_objects_with_versions(backend, visible_camp_ids)
            available_campaigns = [
                {"id": c["id"], "name": c["data"].get("name", "Untitled")}
                for c in campaigns
                if c["data"].get("status") == "active"
            ]
        except Exception:
            pass

    context = {
        "content_types": CONTENT_TYPES,
        "content_type": content_type,
        "available_campaigns": available_campaigns,
    }
    return render(request, "content/create.html", context)


# ---------------------------------------------------------------------------
# content_edit
# ---------------------------------------------------------------------------

@login_required
def content_edit(request, object_id):
    """Edit an existing content object."""
    from core.services import get_services

    principal_id = _get_principal_id(request)
    if not principal_id:
        return redirect("team_create")

    svc = get_services()
    backend = svc["backend"]
    manager = svc["manager"]
    search = svc["search"]
    audit_writer = svc["audit_writer"]

    # Fetch the object — must be owner to edit
    obj_row, latest_data, latest_version = fetch_object_with_latest_version(backend, object_id)
    if not obj_row:
        raise Http404("Content not found.")
    if obj_row["owner_id"] != principal_id:
        raise Http404("Content not found.")

    content_type = obj_row["object_type"]

    if request.method == "POST":
        data = _parse_form_data(request.POST, exclude=("csrfmiddlewaretoken", "content_type"))

        try:
            manager.update(
                object_id, principal_id=principal_id,
                data=data, change_reason="Updated via web UI",
            )
            # Re-index for search
            try:
                search.index_object(
                    object_id=object_id, object_type=content_type,
                    owner_id=principal_id, data=data,
                )
            except Exception:
                pass
            try:
                audit_writer.record(
                    actor_id=principal_id, action=ActionType.UPDATE,
                    target_type=content_type, target_id=object_id,
                )
            except Exception:
                pass
            messages.success(request, "Content updated.")
            return redirect("content_detail", object_id=object_id)
        except Exception as e:
            messages.error(request, f"Failed to update: {e}")

    # GET or failed POST — show edit form
    # Fetch available campaigns
    available_campaigns = []
    try:
        visible_camp_ids = svc["visibility"].visible_object_ids(
            principal_id, object_type="campaign"
        )
        campaigns = fetch_visible_objects_with_versions(backend, visible_camp_ids)
        available_campaigns = [
            {"id": c["id"], "name": c["data"].get("name", "Untitled")}
            for c in campaigns
            if c["data"].get("status") == "active"
        ]
    except Exception:
        pass

    # Prepare tag fields for display as comma-separated strings
    display_data = dict(latest_data)
    for tag_field in TAG_FIELDS:
        val = display_data.get(tag_field)
        if isinstance(val, list):
            display_data[tag_field] = ", ".join(val)

    context = {
        "object_id": object_id,
        "content_type": content_type,
        "content_types": CONTENT_TYPES,
        "data": display_data,
        "available_campaigns": available_campaigns,
    }
    return render(request, "content/edit.html", context)


# ---------------------------------------------------------------------------
# content_detail
# ---------------------------------------------------------------------------

# Map POST action names to (stage_name, reason, success_message)
_STAGE_ACTIONS = {
    "submit_for_review": ("In Review", "Submitted for review", "Content submitted for review."),
    "approve": ("Approved", "Approved by reviewer", "Content approved."),
    "reject": None,  # special: reason from form, goes to Draft
    "schedule": ("Scheduled", "Scheduled for publishing", "Content scheduled."),
    "publish": ("Published", "Published", "Content published."),
}


@login_required
def content_detail(request, object_id):
    """Show content detail with tabs: overview, versions, sharing, audit."""
    from core.services import get_services

    principal_id = _get_principal_id(request)
    if not principal_id:
        return redirect("team_create")

    svc = get_services()
    backend = svc["backend"]
    manager = svc["manager"]
    projections = svc["projections"]
    pipelines = svc["pipelines"]
    audit_writer = svc["audit_writer"]
    search = svc["search"]

    # Verify access: owner or visible through projections
    # Allow tombstoned objects through for owner (to show archived state)
    obj = None
    try:
        obj = manager.get(object_id, principal_id=principal_id)
    except Exception:
        pass

    if obj is None:
        try:
            row = backend.fetch_one(
                "SELECT o.id, o.owner_id, o.lifecycle FROM scoped_objects o "
                "WHERE o.id = ?",
                (object_id,),
            )
            if not row:
                raise Http404("Content not found.")
            # Allow owner to see tombstoned objects
            if row["lifecycle"] == "ARCHIVED" and row["owner_id"] == principal_id:
                pass  # owner can view archived content
            elif row["lifecycle"] == "ARCHIVED":
                raise Http404("Content not found.")
            else:
                visibility = svc["visibility"]
                visible_ids = visibility.visible_object_ids(principal_id)
                if object_id not in visible_ids:
                    raise Http404("Content not found.")
        except Http404:
            raise
        except Exception:
            raise Http404("Content not found.")

    # Handle POST actions — block mutations on tombstoned content
    if request.method == "POST":
        action = request.POST.get("action", "")

        if action == "update_data":
            data = _parse_form_data(request.POST)
            try:
                manager.update(
                    object_id, principal_id=principal_id,
                    data=data, change_reason="Updated via web UI",
                )
                # Re-index
                try:
                    obj_row = backend.fetch_one(
                        "SELECT object_type FROM scoped_objects WHERE id = ?", (object_id,),
                    )
                    search.index_object(
                        object_id=object_id,
                        object_type=obj_row["object_type"] if obj_row else "generic_content",
                        owner_id=principal_id, data=data,
                    )
                except Exception:
                    pass
                try:
                    audit_writer.record(
                        actor_id=principal_id, action=ActionType.UPDATE,
                        target_type="content", target_id=object_id,
                    )
                except Exception:
                    pass
                messages.success(request, "Content updated.")
            except Exception as e:
                messages.error(request, f"Failed to update: {e}")

        elif action == "project":
            scope_id = request.POST.get("scope_id", "")
            if scope_id:
                try:
                    projections.project(
                        scope_id=scope_id, object_id=object_id, projected_by=principal_id,
                    )
                    try:
                        audit_writer.record(
                            actor_id=principal_id, action=ActionType.SHARE,
                            target_type="content", target_id=object_id,
                        )
                    except Exception:
                        pass
                    messages.success(request, "Content shared with scope.")
                except Exception as e:
                    messages.error(request, f"Failed to share: {e}")

        elif action == "revoke_projection":
            scope_id = request.POST.get("scope_id", "")
            if scope_id:
                try:
                    projections.revoke_projection(
                        scope_id=scope_id, object_id=object_id, revoked_by=principal_id,
                    )
                    messages.success(request, "Projection revoked.")
                except Exception as e:
                    messages.error(request, f"Failed to revoke: {e}")

        elif action in _STAGE_ACTIONS:
            try:
                if action == "reject":
                    reason = request.POST.get("reason", "Changes requested by reviewer")
                    target_stage = "Draft"
                    success_msg = "Changes requested. Content returned to Draft."
                else:
                    target_stage, reason, success_msg = _STAGE_ACTIONS[action]

                ok, err = transition_to_stage(
                    backend, pipelines, audit_writer,
                    object_id, principal_id, target_stage, reason,
                )
                if ok:
                    messages.success(request, success_msg)
                else:
                    messages.error(request, err)
            except Exception as e:
                messages.error(request, f"Failed: {e}")

        elif action == "delete":
            try:
                manager.tombstone(
                    object_id, principal_id=principal_id, reason="Deleted via web UI",
                )
                try:
                    audit_writer.record(
                        actor_id=principal_id, action=ActionType.DELETE,
                        target_type="content", target_id=object_id,
                    )
                except Exception:
                    pass
                messages.success(request, "Content deleted.")
                return redirect("content_list")
            except Exception as e:
                messages.error(request, f"Failed to delete: {e}")

        return redirect("content_detail", object_id=object_id)

    # --- GET: Build context for detail page ---
    tab = request.GET.get("tab", "overview")

    obj_row, latest_data, latest_version = fetch_object_with_latest_version(
        backend, object_id, include_tombstoned=True,
    )
    if not obj_row:
        raise Http404("Content not found.")

    is_tombstoned = obj_row["lifecycle"] == "ARCHIVED"
    is_owner = obj_row["owner_id"] == principal_id

    # All versions (for versions tab)
    versions = []
    if tab == "versions":
        try:
            version_rows = backend.fetch_all(
                "SELECT v.id, v.version, v.data_json, v.created_at, v.created_by, v.change_reason "
                "FROM object_versions v WHERE v.object_id = ? "
                "ORDER BY v.version DESC",
                (object_id,),
            )
            for vr in version_rows:
                try:
                    vdata = json.loads(vr["data_json"]) if vr["data_json"] else {}
                except (json.JSONDecodeError, TypeError):
                    vdata = {}
                versions.append({
                    "id": vr["id"],
                    "version": vr["version"],
                    "data": vdata,
                    "created_at": vr["created_at"],
                    "created_by": vr["created_by"],
                    "change_reason": vr["change_reason"],
                })
        except Exception:
            pass

    # Projections (for sharing tab)
    object_projections = []
    if tab == "sharing":
        try:
            proj_list = projections.get_object_projections(object_id, active_only=True)
            for p in proj_list:
                scope_row = backend.fetch_one(
                    "SELECT name FROM scopes WHERE id = ?", (p.scope_id,)
                )
                object_projections.append({
                    "scope_id": p.scope_id,
                    "scope_name": scope_row["name"] if scope_row else p.scope_id,
                    "projected_at": p.projected_at,
                    "projected_by": p.projected_by,
                    "access_level": p.access_level,
                })
        except Exception:
            pass

    # Available scopes to share with (for sharing tab)
    available_scopes = []
    if tab == "sharing" and is_owner:
        try:
            scope_rows = backend.fetch_all(
                "SELECT s.id, s.name FROM scopes s "
                "JOIN scope_memberships sm ON sm.scope_id = s.id "
                "WHERE sm.principal_id = ? AND s.lifecycle = 'ACTIVE'",
                (principal_id,),
            )
            projected_scope_ids = {p["scope_id"] for p in object_projections}
            available_scopes = [
                {"id": sr["id"], "name": sr["name"]}
                for sr in scope_rows
                if sr["id"] not in projected_scope_ids
            ]
        except Exception:
            pass

    # Audit entries (for audit tab)
    audit_entries = []
    if tab == "audit":
        try:
            audit_entries = backend.fetch_all(
                "SELECT * FROM audit_trail WHERE target_id = ? ORDER BY timestamp DESC LIMIT 50",
                (object_id,),
            )
        except Exception:
            pass

    # Current pipeline stage
    stage_name = get_current_stage_name(backend, pipelines, object_id)

    # Blobs
    blobs_list = []
    try:
        blob_rows = backend.fetch_all(
            "SELECT id, filename, content_type, size_bytes, created_at "
            "FROM blobs WHERE object_id = ? AND lifecycle = 'ACTIVE' "
            "ORDER BY created_at ASC",
            (object_id,),
        )
        blobs_list = [dict(b) for b in blob_rows] if blob_rows else []
    except Exception:
        pass

    context = {
        "obj": {
            "id": object_id,
            "object_type": obj_row["object_type"],
            "owner_id": obj_row["owner_id"],
            "created_at": obj_row["created_at"],
            "lifecycle": obj_row["lifecycle"],
        },
        "is_owner": is_owner,
        "is_tombstoned": is_tombstoned,
        "data": latest_data,
        "title": get_content_title(latest_data),
        "latest_version": latest_version,
        "active_tab": tab,
        "versions": versions,
        "projections": object_projections,
        "available_scopes": available_scopes,
        "audit_entries": audit_entries or [],
        "current_stage": stage_name,
        "blobs": blobs_list,
    }
    return render(request, "content/detail.html", context)


# ---------------------------------------------------------------------------
# content_search
# ---------------------------------------------------------------------------

@login_required
def content_search(request):
    """Search content visible to the current user with filters."""
    from core.services import get_services

    principal_id = _get_principal_id(request)
    if not principal_id:
        return redirect("team_create")

    svc = get_services()
    backend = svc["backend"]
    visibility = svc["visibility"]
    search = svc["search"]
    pipelines = svc["pipelines"]

    query = request.GET.get("q", "").strip()
    type_filter = request.GET.get("type", "")
    stage_filter = request.GET.get("stage", "")
    tag_filter = request.GET.get("tag", "")
    date_from = request.GET.get("date_from", "")
    date_to = request.GET.get("date_to", "")

    results = []
    enriched_results = []

    try:
        visible_ids = visibility.visible_object_ids(
            principal_id, object_type=type_filter or None
        )
    except Exception:
        visible_ids = []

    if query and visible_ids:
        try:
            results = search.search_with_visibility(
                query, principal_id=principal_id, visible_object_ids=visible_ids
            )
        except Exception:
            pass
    elif not query and visible_ids:
        # No text query but filters applied — show all visible items
        results = [type("R", (), {"object_id": oid, "object_type": "", "snippet": ""})()
                   for oid in visible_ids]

    # Enrich results with full object data for filtering
    if results:
        items = fetch_visible_objects_with_versions(backend, visible_ids)
        items_by_id = {item["id"]: item for item in items}

        for r in results:
            oid = r.object_id if hasattr(r, "object_id") else r.get("object_id", "")
            item = items_by_id.get(oid)
            if not item:
                continue

            # Apply stage filter
            if stage_filter:
                stage_name = get_current_stage_name(backend, pipelines, oid)
                if stage_name != stage_filter:
                    continue
                item["stage_name"] = stage_name
            else:
                item["stage_name"] = get_current_stage_name(backend, pipelines, oid)

            # Apply tag filter
            if tag_filter:
                obj_tags = item["data"].get("tags", [])
                if isinstance(obj_tags, str):
                    obj_tags = [t.strip() for t in obj_tags.split(",")]
                if tag_filter not in obj_tags:
                    continue

            # Apply date range filter
            created = item.get("created_at", "")
            if date_from and created and created < date_from:
                continue
            if date_to and created and created > date_to + "T23:59:59":
                continue

            item["snippet"] = getattr(r, "snippet", "") if hasattr(r, "snippet") else ""
            enriched_results.append(item)

    # Fetch available campaigns for filter dropdown
    available_campaigns = []
    try:
        camp_ids = visibility.visible_object_ids(principal_id, object_type="campaign")
        camps = fetch_visible_objects_with_versions(backend, camp_ids)
        available_campaigns = [
            {"id": c["id"], "name": c["data"].get("name", "Untitled")}
            for c in camps
        ]
    except Exception:
        pass

    context = {
        "query": query,
        "results": enriched_results,
        "result_count": len(enriched_results),
        "type_filter": type_filter,
        "stage_filter": stage_filter,
        "tag_filter": tag_filter,
        "date_from": date_from,
        "date_to": date_to,
        "content_types": CONTENT_TYPES,
        "available_campaigns": available_campaigns,
        "stages": ["Draft", "In Review", "Approved", "Scheduled", "Published"],
    }
    return render(request, "content/search.html", context)


# ---------------------------------------------------------------------------
# review_pending
# ---------------------------------------------------------------------------

@login_required
def review_pending(request):
    """Show content items in 'In Review' stage for the user's team."""
    from core.services import get_services

    principal_id = _get_principal_id(request)
    if not principal_id:
        return redirect("team_create")

    svc = get_services()
    backend = svc["backend"]
    pipelines = svc["pipelines"]

    # Handle POST actions (approve / reject from the review queue)
    if request.method == "POST":
        action = request.POST.get("action", "")
        object_id = request.POST.get("object_id", "")
        audit_writer = svc["audit_writer"]

        if object_id and action in ("approve", "reject"):
            try:
                if action == "approve":
                    target_stage = "Approved"
                    reason = "Approved by reviewer"
                    msg = "Content approved."
                else:
                    target_stage = "Draft"
                    reason = request.POST.get("reason", "Changes requested by reviewer")
                    msg = "Changes requested. Content returned to Draft."

                ok, err = transition_to_stage(
                    backend, pipelines, audit_writer,
                    object_id, principal_id, target_stage, reason,
                )
                if ok:
                    messages.success(request, msg)
                else:
                    messages.error(request, err)
            except Exception as e:
                messages.error(request, f"Action failed: {e}")

        return redirect("review_pending")

    # GET: Find all objects currently in "In Review" stage
    items = []
    try:
        pipeline_row = backend.fetch_one(
            "SELECT id FROM pipelines WHERE name = 'Content Pipeline' AND lifecycle = 'ACTIVE'", ()
        )
        if pipeline_row:
            review_stage = backend.fetch_one(
                "SELECT id FROM stages WHERE pipeline_id = ? AND name = 'In Review'",
                (pipeline_row["id"],),
            )
            if review_stage:
                rows = backend.fetch_all(
                    "SELECT st.object_id, st.transitioned_at, st.transitioned_by "
                    "FROM stage_transitions st "
                    "WHERE st.to_stage_id = ? "
                    "AND st.id IN ("
                    "  SELECT MAX(id) FROM stage_transitions GROUP BY object_id"
                    ") "
                    "ORDER BY st.transitioned_at DESC",
                    (review_stage["id"],),
                )

                visibility = svc["visibility"]
                visible_ids = set(visibility.visible_object_ids(principal_id))

                for row in rows:
                    oid = row["object_id"]
                    if oid not in visible_ids:
                        continue

                    obj_row, data, _ = fetch_object_with_latest_version(backend, oid)
                    if not obj_row:
                        continue

                    # Resolve submitter display name
                    submitter_name = row["transitioned_by"]
                    try:
                        p_row = backend.fetch_one(
                            "SELECT display_name FROM principals WHERE id = ?",
                            (row["transitioned_by"],),
                        )
                        if p_row and p_row["display_name"]:
                            submitter_name = p_row["display_name"]
                    except Exception:
                        pass

                    items.append({
                        "id": oid,
                        "object_type": obj_row["object_type"],
                        "title": get_content_title(data),
                        "submitted_by": submitter_name,
                        "submitted_at": row["transitioned_at"],
                    })
    except Exception:
        pass

    context = {"items": items}
    return render(request, "review/pending.html", context)


# ---------------------------------------------------------------------------
# audit_list
# ---------------------------------------------------------------------------

@login_required
def audit_list(request):
    """Show the audit trail."""
    from core.services import get_services

    principal_id = _get_principal_id(request)
    if not principal_id:
        return redirect("team_create")

    svc = get_services()
    backend = svc["backend"]

    action_filter = request.GET.get("action", "")

    try:
        if action_filter:
            entries = backend.fetch_all(
                "SELECT * FROM audit_trail WHERE action = ? ORDER BY timestamp DESC LIMIT 100",
                (action_filter,),
            )
        else:
            entries = backend.fetch_all(
                "SELECT * FROM audit_trail ORDER BY timestamp DESC LIMIT 100", ()
            )
    except Exception:
        entries = []

    try:
        action_types = backend.fetch_all(
            "SELECT DISTINCT action FROM audit_trail ORDER BY action", ()
        )
    except Exception:
        action_types = []

    context = {
        "entries": entries or [],
        "action_types": action_types or [],
        "active_action": action_filter,
    }
    return render(request, "audit/list.html", context)


# ---------------------------------------------------------------------------
# notifications_list
# ---------------------------------------------------------------------------

@login_required
def notifications_list(request):
    """Show notifications inbox."""
    from core.services import get_services

    principal_id = _get_principal_id(request)
    if not principal_id:
        return redirect("team_create")

    svc = get_services()
    backend = svc["backend"]

    if request.method == "POST":
        notification_id = request.POST.get("notification_id")
        if notification_id:
            try:
                with backend.transaction() as tx:
                    tx.execute(
                        "UPDATE notifications SET status = 'read' WHERE id = ? AND recipient_id = ?",
                        (notification_id, principal_id),
                    )
                    tx.commit()
            except Exception:
                pass
        return redirect("notifications_list")

    try:
        notifications = backend.fetch_all(
            "SELECT * FROM notifications WHERE recipient_id = ? ORDER BY created_at DESC LIMIT 50",
            (principal_id,),
        )
    except Exception:
        notifications = []

    context = {"notifications": notifications or []}
    return render(request, "notifications/list.html", context)


# ---------------------------------------------------------------------------
# Campaigns
# ---------------------------------------------------------------------------

@login_required
def campaign_list(request):
    """List all campaigns visible to the current user."""
    from core.services import get_services

    principal_id = _get_principal_id(request)
    if not principal_id:
        return redirect("team_create")

    svc = get_services()
    backend = svc["backend"]
    visibility = svc["visibility"]

    try:
        visible_ids = visibility.visible_object_ids(principal_id, object_type="campaign")
    except Exception:
        visible_ids = []

    campaigns = fetch_visible_objects_with_versions(backend, visible_ids, sort="created")

    # Count content items linked to each campaign
    for camp in campaigns:
        try:
            row = backend.fetch_one(
                "SELECT COUNT(*) as cnt FROM object_versions v "
                "JOIN scoped_objects o ON o.id = v.object_id "
                "WHERE v.version = (SELECT MAX(v2.version) FROM object_versions v2 WHERE v2.object_id = o.id) "
                "AND o.lifecycle != 'ARCHIVED' "
                "AND v.data_json LIKE ?",
                (f'%"campaign_id": "{camp["id"]}"%',),
            )
            camp["content_count"] = row["cnt"] if row else 0
        except Exception:
            camp["content_count"] = 0

    context = {"campaigns": campaigns}
    return render(request, "content/campaigns/list.html", context)


@login_required
def campaign_create(request):
    """Create a new campaign."""
    from core.services import get_services

    principal_id = _get_principal_id(request)
    if not principal_id:
        return redirect("team_create")

    svc = get_services()
    backend = svc["backend"]
    manager = svc["manager"]
    projections = svc["projections"]
    audit_writer = svc["audit_writer"]

    if request.method == "POST":
        data = {
            "name": request.POST.get("name", "").strip(),
            "goal": request.POST.get("goal", "").strip(),
            "deadline": request.POST.get("deadline", ""),
            "status": request.POST.get("status", "active"),
        }

        if not data["name"]:
            messages.error(request, "Campaign name is required.")
            return render(request, "content/campaigns/create.html", {"data": data})

        try:
            obj, version = manager.create(
                object_type="campaign",
                owner_id=principal_id,
                data=data,
                change_reason="Created campaign",
            )
        except Exception as e:
            messages.error(request, f"Failed to create campaign: {e}")
            return render(request, "content/campaigns/create.html", {"data": data})

        # Auto-project into team scope
        team_id, _ = _get_team(backend, principal_id)
        if team_id:
            try:
                projections.project(
                    scope_id=team_id, object_id=obj.id, projected_by=principal_id,
                )
            except Exception:
                pass

        try:
            audit_writer.record(
                actor_id=principal_id, action=ActionType.CREATE,
                target_type="campaign", target_id=obj.id,
            )
        except Exception:
            pass

        messages.success(request, "Campaign created.")
        return redirect("campaign_detail", campaign_id=obj.id)

    return render(request, "content/campaigns/create.html", {"data": {}})


@login_required
def campaign_detail(request, campaign_id):
    """Show campaign detail with linked content items."""
    from core.services import get_services

    principal_id = _get_principal_id(request)
    if not principal_id:
        return redirect("team_create")

    svc = get_services()
    backend = svc["backend"]
    manager = svc["manager"]
    visibility = svc["visibility"]
    pipelines = svc["pipelines"]
    audit_writer = svc["audit_writer"]

    # Fetch campaign
    obj_row, data, latest_version = fetch_object_with_latest_version(backend, campaign_id)
    if not obj_row or obj_row["object_type"] != "campaign":
        raise Http404("Campaign not found.")

    is_owner = obj_row["owner_id"] == principal_id

    # Handle POST: update campaign
    if request.method == "POST":
        action = request.POST.get("action", "")

        if action == "update" and is_owner:
            new_data = {
                "name": request.POST.get("name", data.get("name", "")),
                "goal": request.POST.get("goal", data.get("goal", "")),
                "deadline": request.POST.get("deadline", data.get("deadline", "")),
                "status": request.POST.get("status", data.get("status", "active")),
            }
            try:
                manager.update(
                    campaign_id, principal_id=principal_id,
                    data=new_data, change_reason="Updated campaign",
                )
                try:
                    audit_writer.record(
                        actor_id=principal_id, action=ActionType.UPDATE,
                        target_type="campaign", target_id=campaign_id,
                    )
                except Exception:
                    pass
                messages.success(request, "Campaign updated.")
            except Exception as e:
                messages.error(request, f"Failed to update: {e}")

        elif action == "delete" and is_owner:
            try:
                manager.tombstone(
                    campaign_id, principal_id=principal_id, reason="Deleted campaign",
                )
                try:
                    audit_writer.record(
                        actor_id=principal_id, action=ActionType.DELETE,
                        target_type="campaign", target_id=campaign_id,
                    )
                except Exception:
                    pass
                messages.success(request, "Campaign deleted.")
                return redirect("campaign_list")
            except Exception as e:
                messages.error(request, f"Failed to delete: {e}")

        return redirect("campaign_detail", campaign_id=campaign_id)

    # Fetch linked content items
    linked_content = []
    try:
        visible_ids = visibility.visible_object_ids(principal_id)
        all_items = fetch_visible_objects_with_versions(backend, visible_ids)
        for item in all_items:
            if item["data"].get("campaign_id") == campaign_id:
                item["stage_name"] = get_current_stage_name(backend, pipelines, item["id"])
                linked_content.append(item)
    except Exception:
        pass

    # Refresh data after possible update
    if request.method != "POST":
        obj_row, data, latest_version = fetch_object_with_latest_version(backend, campaign_id)

    context = {
        "campaign": {
            "id": campaign_id,
            "owner_id": obj_row["owner_id"],
            "created_at": obj_row["created_at"],
        },
        "data": data,
        "is_owner": is_owner,
        "linked_content": linked_content,
        "content_count": len(linked_content),
    }
    return render(request, "content/campaigns/detail.html", context)


# ---------------------------------------------------------------------------
# Calendar
# ---------------------------------------------------------------------------

@login_required
def calendar_view(request):
    """Calendar view showing content items with due dates."""
    from core.services import get_services

    principal_id = _get_principal_id(request)
    if not principal_id:
        return redirect("dashboard")

    svc = get_services()
    backend = svc["backend"]
    visibility = svc["visibility"]
    pipelines = svc["pipelines"]

    visible_ids = visibility.visible_object_ids(principal_id)
    items = fetch_visible_objects_with_versions(backend, visible_ids)

    # Filter to items with due dates and add stage info
    scheduled_items = []
    for item in items:
        due_date = item["data"].get("due_date", "")
        if due_date:
            item["stage_name"] = get_current_stage_name(backend, pipelines, item["id"]) or "Draft"
            scheduled_items.append(item)

    # Sort by due date
    scheduled_items.sort(key=lambda x: x["data"].get("due_date", ""))

    context = {
        "items": scheduled_items,
    }
    return render(request, "content/calendar.html", context)


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------

@login_required
def content_analytics(request, object_id):
    """Show analytics for a content item across platforms."""
    from core.services import get_services

    principal_id = _get_principal_id(request)
    if not principal_id:
        return redirect("dashboard")

    svc = get_services()
    backend = svc["backend"]

    obj_row, data, latest_version = fetch_object_with_latest_version(backend, object_id)
    if not obj_row:
        raise Http404("Content not found.")

    from integrations.analytics import AnalyticsService
    from integrations.models import PlatformConnection

    analytics_svc = AnalyticsService(backend, svc["manager"], svc["audit_writer"])

    # Pull fresh analytics if requested
    if request.method == "POST" and request.POST.get("action") == "refresh":
        connections = PlatformConnection.objects.filter(
            user=request.user, is_active=True
        )
        if not connections.exists():
            messages.info(request, "No platforms connected. Connect a platform to pull analytics.")
        else:
            pulled = 0
            for conn in connections:
                result = analytics_svc.pull_analytics(
                    object_id, conn.platform, {}, principal_id
                )
                if result:
                    pulled += 1
            if pulled:
                messages.success(request, f"Analytics refreshed from {pulled} platform(s).")
            else:
                messages.info(request, "No analytics data available yet. Platform API integrations are pending.")
        return redirect("content_analytics", object_id=object_id)

    # Get all analytics snapshots for this content
    all_analytics = analytics_svc.get_all_analytics(object_id)

    # Group by platform, keep latest per platform
    by_platform = {}
    for snap in all_analytics:
        plat = snap.get("platform", "unknown")
        if plat not in by_platform:
            by_platform[plat] = snap

    from integrations.platforms.registry import PLATFORM_DISPLAY_NAMES
    platform_analytics = []
    for plat, snap in by_platform.items():
        platform_analytics.append({
            "platform": plat,
            "display_name": PLATFORM_DISPLAY_NAMES.get(plat, plat.title()),
            "metrics": snap.get("metrics", {}),
            "pulled_at": snap.get("pulled_at", ""),
        })

    context = {
        "object_id": object_id,
        "title": get_content_title(data),
        "data": data,
        "platform_analytics": platform_analytics,
        "has_analytics": bool(platform_analytics),
    }
    return render(request, "content/analytics.html", context)


# ---------------------------------------------------------------------------
# Trends
# ---------------------------------------------------------------------------

@login_required
def trends_view(request):
    """Show trending topics across social media platforms.

    Until real platform trend APIs are connected, shows an empty state
    with links to connect each platform.
    """
    from integrations.platforms.registry import PLATFORM_DISPLAY_NAMES
    from integrations.models import PlatformConnection

    connected = set(
        PlatformConnection.objects.filter(user=request.user, is_active=True)
        .values_list("platform", flat=True)
    )

    platforms = [
        {"key": k, "name": v, "connected": k in connected}
        for k, v in PLATFORM_DISPLAY_NAMES.items()
    ]

    context = {
        "platforms": platforms,
        "has_connections": bool(connected),
    }
    return render(request, "content/trends.html", context)
