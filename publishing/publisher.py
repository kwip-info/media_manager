"""Publishing orchestrator -- pushes content to connected platforms."""
import json

from integrations.platforms.registry import get_adapter


def publish_content(backend, object_id, principal_id, platform_connections):
    """Publish content to all connected platforms.

    Args:
        backend: Scoped storage backend
        object_id: The content object ID
        principal_id: Acting user's principal ID
        platform_connections: List of PlatformConnection model instances

    Returns:
        List of result dicts with status per platform
    """
    ver_row = backend.fetch_one(
        "SELECT data_json FROM object_versions WHERE object_id = ? ORDER BY version DESC LIMIT 1",
        (object_id,),
    )
    if not ver_row:
        return [{"platform": "unknown", "status": "error", "error": "No content data found"}]

    data = json.loads(ver_row["data_json"]) if ver_row["data_json"] else {}

    results = []
    for conn in platform_connections:
        if not conn.is_active:
            continue

        try:
            adapter = get_adapter(conn.platform)
        except ValueError:
            results.append({"platform": conn.platform, "status": "error", "error": "Unknown platform"})
            continue

        try:
            result = adapter.publish(data, {"access_token": "simulated"})
            result["platform"] = conn.platform
            result["account_name"] = conn.account_name
            results.append(result)
        except Exception as e:
            results.append({"platform": conn.platform, "status": "error", "error": str(e)})

    return results
