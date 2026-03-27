"""
Shared query helpers for fetching Scoped objects with their latest version data.
"""
import json


def fetch_object_with_latest_version(backend, object_id, include_tombstoned=False):
    """Fetch an object row and its latest version data.

    Returns (obj_row, data_dict, version_row) or (None, {}, None).
    """
    if include_tombstoned:
        obj_row = backend.fetch_one(
            "SELECT o.id, o.object_type, o.owner_id, o.created_at, o.lifecycle "
            "FROM scoped_objects o WHERE o.id = ?",
            (object_id,),
        )
    else:
        obj_row = backend.fetch_one(
            "SELECT o.id, o.object_type, o.owner_id, o.created_at, o.lifecycle "
            "FROM scoped_objects o WHERE o.id = ? AND o.lifecycle != 'ARCHIVED'",
            (object_id,),
        )
    if not obj_row:
        return None, {}, None

    ver_row = backend.fetch_one(
        "SELECT v.version, v.data_json, v.created_at, v.change_reason, v.created_by "
        "FROM object_versions v WHERE v.object_id = ? "
        "ORDER BY v.version DESC LIMIT 1",
        (object_id,),
    )

    data = {}
    if ver_row and ver_row["data_json"]:
        try:
            data = json.loads(ver_row["data_json"])
        except (json.JSONDecodeError, TypeError):
            pass

    return obj_row, data, ver_row


def fetch_visible_objects_with_versions(backend, visible_ids, sort="created",
                                        type_filter=None):
    """Fetch multiple objects with their latest version data.

    Returns a list of dicts with object metadata + parsed data.
    """
    if not visible_ids:
        return []

    placeholders = ",".join("?" for _ in visible_ids)
    order_clause = "o.created_at DESC" if sort != "updated" else "v.created_at DESC"

    try:
        rows = backend.fetch_all(
            f"SELECT o.id, o.object_type, o.owner_id, o.created_at, o.lifecycle, "
            f"v.version, v.data_json, v.created_at as version_created_at "
            f"FROM scoped_objects o "
            f"JOIN object_versions v ON v.object_id = o.id "
            f"WHERE o.id IN ({placeholders}) "
            f"AND o.lifecycle != 'ARCHIVED' "
            f"AND v.version = ("
            f"  SELECT MAX(v2.version) FROM object_versions v2 WHERE v2.object_id = o.id"
            f") "
            f"ORDER BY {order_clause}",
            tuple(visible_ids),
        )
    except Exception:
        return []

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


def get_content_title(data):
    """Extract a display title from content data dict."""
    return data.get("title") or data.get("text", "Untitled")[:60]
