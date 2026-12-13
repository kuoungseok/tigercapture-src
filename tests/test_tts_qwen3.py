from __future__ import annotations

from pathlib import Path


def _fake_qwen3_root(root: Path) -> Path:
    package = root / "python"
    (package / "qwen_tts").mkdir(parents=True)
    (package / "soundfile.py").write_text("# fake soundfile\n", encoding="utf-8")
    (package / "qwen_tts-0.1.0.dist-info").mkdir()
    (package / "qwen_tts-0.1.0.dist-info" / "METADATA").write_text("Version: 0.1.0\n", encoding="utf-8")
    return root


def test_qwen3_is_default_provider_and_aliases(monkeypatch):
    import app.tts_setup as tts_setup
    from app.tts_qwen3 import QWEN3_PROVIDER_ID

    monkeypatch.setattr(tts_setup, "_settings_value", lambda _key, default="": default)
    assert tts_setup.TTS_DEFAULT_PROVIDER_ID == QWEN3_PROVIDER_ID
    assert tts_setup.TTS_PROVIDER_ID == "style_bert_vits2_sidecar"
    assert tts_setup.saved_tts_selected_provider({}) == QWEN3_PROVIDER_ID
    for alias in ("qwen3", "qwen3_tts", "qwen-tts", QWEN3_PROVIDER_ID):
        assert tts_setup._normalize_provider_id(alias) == QWEN3_PROVIDER_ID


def test_qwen3_provider_status_and_plan(tmp_path):
    from app.tts_qwen3 import QWEN3_ENV_ROOT, QWEN3_PROVIDER_ID
    from app.tts_setup import TTS_ENV_PROVIDER, tts_install_plan, tts_provider_options, tts_provider_status

    root = _fake_qwen3_root(tmp_path / "qwen3")
    env = {TTS_ENV_PROVIDER: QWEN3_PROVIDER_ID, QWEN3_ENV_ROOT: str(root)}
    status = tts_provider_status(env)
    plan = tts_install_plan(tmp_path / "qwen3_target", provider_id=QWEN3_PROVIDER_ID)

    assert status["provider_id"] == QWEN3_PROVIDER_ID
    assert status["available"] is True
    assert status["requires_server"] is False
    assert status["root"]["model_names"][0] == "Sohee"
    assert plan["target_root"].endswith("qwen3_target")
    assert plan["commands"]["install"][1].endswith("install_qwen3_tts.py")
    assert tts_provider_options(env)[0]["provider_id"] == QWEN3_PROVIDER_ID


def test_qwen3_language_mapping_and_model_override():
    from app.tts_qwen3 import QWEN3_DEFAULT_MODEL, QWEN3_ENV_MODEL, qwen3_language_code_for_voice, qwen3_model_id

    assert qwen3_language_code_for_voice("Sohee", language="ko") == "Korean"
    assert qwen3_language_code_for_voice("Ryan", language="ja") == "Japanese"
    assert qwen3_language_code_for_voice("Ryan", language="") == "Auto"
    assert qwen3_language_code_for_voice("Ryan", language="xx") == "Auto"
    assert qwen3_model_id({}) == QWEN3_DEFAULT_MODEL
    assert qwen3_model_id({QWEN3_ENV_MODEL: "Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice"}).endswith("0.6B-CustomVoice")


def test_connect_installed_qwen3_rejects_incomplete_root(tmp_path):
    from app.tts_qwen3 import connect_installed_qwen3

    assert connect_installed_qwen3(tmp_path / "missing")["ok"] is False
    assert connect_installed_qwen3(_fake_qwen3_root(tmp_path / "ok"))["ok"] is True


def test_synthesize_qwen3_builds_subprocess_command(monkeypatch, tmp_path):
    import app.tts_qwen3 as qwen3

    root = _fake_qwen3_root(tmp_path / "qwen3")
    captured = {}

    def _fake_run(command, **kwargs):
        if "command" not in captured:
            captured["command"] = command
        Path(command[command.index("--output") + 1]).write_bytes(b"RIFF$\x00\x00\x00WAVEfmt ")
        return type("Done", (), {"returncode": 0, "stdout": "", "stderr": ""})()

    monkeypatch.setattr(qwen3.subprocess, "run", _fake_run)
    result = qwen3.synthesize_qwen3_voice(
        text="hello", output_path=tmp_path / "out.wav", voice="Ryan", language="en", root=root
    )
    command = captured["command"]
    assert command[command.index("--language") + 1] == "English"
    assert command[command.index("--voice") + 1] == "Ryan"
    assert result.model_name == "Ryan"
    assert result.byte_count > 0
