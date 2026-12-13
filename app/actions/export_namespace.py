"""Dialog-free timeline export action registrations."""
from __future__ import annotations

from typing import Any

from app.actions.schema import schema_object


def register_export_actions(registry: Any) -> None:
    registry.register_adapter_action(
        "editor.export.video",
        "Export the current main timeline to an MP4 file without any dialogs.",
        "export",
        "editor_export_video",
        params_schema=schema_object(
            {"path": {"type": "string"}},
            required=("path",),
        ),
        required=("path",),
        mutating=False,
        requires_owner=True,
        changed=False,
        async_kind="render",
        dry_summary="current timeline would be exported to MP4",
    )
    registry.register_adapter_action(
        "editor.export.status",
        "Read the state of the latest dialog-free timeline export.",
        "export",
        "editor_export_status",
        params_schema=schema_object(),
        mutating=False,
        requires_owner=True,
        changed=False,
        dry_summary="timeline export status would be read",
    )
