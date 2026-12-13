from __future__ import annotations

from pathlib import Path

from app.actions.registry import build_default_action_registry


class _Owner:
    def __init__(self) -> None:
        self.calls: list = []

    def _on_export(self, *, output_path=None):
        self.calls.append(output_path)
        return {"state": "running", "output_path": str(output_path), "progress": 0,
                "stage": "", "size": 0, "error": ""}


def test_registry_has_export_actions_with_schemas():
    registry = build_default_action_registry(_Owner())
    rows = {row["id"]: row for row in registry.list_actions()}
    assert "editor.export.video" in rows
    assert "editor.export.status" in rows
    assert "path" in rows["editor.export.video"]["params_schema"]["properties"]
    assert rows["editor.export.video"]["params_schema"]["required"] == ["path"]


def test_export_video_calls_owner_with_output_path(tmp_path):
    owner = _Owner()
    registry = build_default_action_registry(owner)
    out = str(tmp_path / "x.mp4")
    res = registry.execute("editor.export.video", {"path": out}).to_dict()
    assert res["ok"] is True
    assert owner.calls == [out]
    assert res["result"]["state"] == "running"
    dry = registry.execute("editor.export.video", {"path": out}, dry_run=True).to_dict()
    assert dry["ok"] is True
    assert owner.calls == [out]


def test_export_status_idle_then_state():
    owner = _Owner()
    registry = build_default_action_registry(owner)
    assert registry.execute("editor.export.status", {}).to_dict()["result"] == {"state": "idle"}
    owner._automation_export_state = {"state": "done", "progress": 100}
    assert registry.execute("editor.export.status", {}).to_dict()["result"]["state"] == "done"


def test_on_export_automation_empty_timeline_returns_error_without_messagebox(monkeypatch, tmp_path):
    from app import video_editor_export_workflow as wf

    def _fail(*a, **k):
        raise AssertionError("QMessageBox must not be shown in automation mode")

    for name in ("warning", "question", "critical", "information"):
        monkeypatch.setattr(wf.QMessageBox, name, _fail)

    class _Win:
        def _active_track(self):
            return None

    win = _Win()
    state = wf._on_export(win, output_path=tmp_path / "o.mp4")
    assert state["state"] == "error"
    assert win._automation_export_state is state
