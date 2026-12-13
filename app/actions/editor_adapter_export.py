"""Dialog-free timeline export action adapter helpers."""
from __future__ import annotations

from typing import Any


class ExportAdapterMixin:
    def editor_export_video(self, *, path: str) -> dict[str, Any]:
        owner = self.owner
        if owner is None:
            raise RuntimeError("no editor owner")
        if not str(path or "").strip():
            raise RuntimeError("path is required")
        method = getattr(owner, "_on_export", None)
        if not callable(method):
            raise RuntimeError("timeline export bridge is unavailable")
        return dict(method(output_path=str(path)) or {})

    def editor_export_status(self) -> dict[str, Any]:
        owner = self.owner
        if owner is None:
            raise RuntimeError("no editor owner")
        state = getattr(owner, "_automation_export_state", None)
        return dict(state) if state else {"state": "idle"}


__all__ = ["ExportAdapterMixin"]
