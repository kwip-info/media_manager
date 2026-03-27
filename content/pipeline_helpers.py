"""
Pipeline transition helpers. Eliminates duplicated stage transition boilerplate
across content views.
"""
from scoped.types import ActionType


def transition_to_stage(backend, pipelines, audit_writer, object_id, principal_id,
                        target_stage_name, reason):
    """Transition an object to a named pipeline stage.

    Returns (success: bool, error_message: str | None).
    """
    pipeline_row = backend.fetch_one(
        "SELECT id FROM pipelines WHERE name = 'Content Pipeline' AND lifecycle = 'ACTIVE'", ()
    )
    if not pipeline_row:
        return False, "Content Pipeline not found. Run setup_pipeline first."

    stage_row = backend.fetch_one(
        "SELECT id FROM stages WHERE pipeline_id = ? AND name = ?",
        (pipeline_row["id"], target_stage_name),
    )
    if not stage_row:
        return False, f"Stage '{target_stage_name}' not found."

    current = pipelines.get_current_stage(object_id)
    from_id = current.to_stage_id if current else None

    pipelines.transition(
        object_id=object_id,
        to_stage_id=stage_row["id"],
        transitioned_by=principal_id,
        from_stage_id=from_id,
        reason=reason,
    )

    try:
        audit_writer.record(
            actor_id=principal_id,
            action=ActionType.UPDATE,
            target_type="content",
            target_id=object_id,
        )
    except Exception:
        pass

    return True, None


def get_current_stage_name(backend, pipelines, object_id):
    """Return the current pipeline stage name for an object, or None."""
    try:
        stage = pipelines.get_current_stage(object_id)
        if stage:
            stage_row = backend.fetch_one(
                "SELECT name FROM stages WHERE id = ?", (stage.to_stage_id,)
            )
            return stage_row["name"] if stage_row else None
    except Exception:
        pass
    return None
