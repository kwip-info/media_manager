"""Analytics service — pulls and stores metrics from connected platforms."""

import json
from datetime import datetime, timezone

from integrations.platforms.registry import get_adapter


class AnalyticsService:
    """Fetch and store platform analytics as Scoped objects."""

    def __init__(self, backend, manager, audit_writer):
        self.backend = backend
        self.manager = manager
        self.audit_writer = audit_writer

    def pull_analytics(self, content_object_id, platform, credentials, principal_id):
        """Pull analytics from a platform adapter and store as a Scoped object.

        Returns the analytics data dict, or None if no data was available.
        """
        adapter = get_adapter(platform)
        raw = adapter.get_analytics(content_object_id, credentials)

        if not raw:
            return None

        analytics_data = {
            "content_object_id": content_object_id,
            "platform": platform,
            "metrics": raw,
            "pulled_at": datetime.now(timezone.utc).isoformat(),
        }

        # Store as a Scoped object (type: analytics_snapshot)
        obj, ver = self.manager.create(
            object_type="analytics_snapshot",
            owner_id=principal_id,
            data=analytics_data,
        )
        analytics_data["snapshot_id"] = obj.id

        return analytics_data

    def get_latest_analytics(self, content_object_id, platform=None):
        """Retrieve the most recent analytics snapshot for a content item.

        Returns dict or None.
        """
        if platform:
            row = self.backend.fetch_one(
                """SELECT ov.data_json FROM scoped_objects o
                   JOIN object_versions ov ON o.id = ov.object_id
                   WHERE o.object_type = 'analytics_snapshot' AND o.lifecycle = 'ACTIVE'
                   AND ov.data_json LIKE ? AND ov.data_json LIKE ?
                   ORDER BY ov.created_at DESC LIMIT 1""",
                (f'%"content_object_id": "{content_object_id}"%',
                 f'%"platform": "{platform}"%'),
            )
        else:
            row = self.backend.fetch_one(
                """SELECT ov.data_json FROM scoped_objects o
                   JOIN object_versions ov ON o.id = ov.object_id
                   WHERE o.object_type = 'analytics_snapshot' AND o.lifecycle = 'ACTIVE'
                   AND ov.data_json LIKE ?
                   ORDER BY ov.created_at DESC LIMIT 1""",
                (f'%"content_object_id": "{content_object_id}"%',),
            )

        if not row:
            return None

        return json.loads(row["data_json"]) if row["data_json"] else None

    def get_all_analytics(self, content_object_id):
        """Retrieve all analytics snapshots for a content item.

        Returns list of dicts.
        """
        rows = self.backend.fetch_all(
            """SELECT ov.data_json FROM scoped_objects o
               JOIN object_versions ov ON o.id = ov.object_id
               WHERE o.object_type = 'analytics_snapshot' AND o.lifecycle = 'ACTIVE'
               AND ov.data_json LIKE ?
               ORDER BY ov.created_at DESC""",
            (f'%"content_object_id": "{content_object_id}"%',),
        )

        results = []
        for row in rows:
            if row["data_json"]:
                results.append(json.loads(row["data_json"]))
        return results
