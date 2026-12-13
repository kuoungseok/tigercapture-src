"""Optional local Qwen3-TTS provider boundary.

Qwen3-TTS pulls a torch/model stack. Keep imports lazy and keep installed
packages under external/tools so the editor can start without the runtime
installed.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any, Mapping

from app.tts_synthesis import VoiceSynthesisResult


QWEN3_PROVIDER_ID = "qwen3_tts_local"
QWEN3_SCHEMA_VERSION = "tigercapture.tts_qwen3.v1"
QWEN3_ENV_ROOT = "TIGERCAPTURE_QWEN3_TTS_ROOT"
QWEN3_ENV_MODEL = "TIGERCAPTURE_QWEN3_TTS_MODEL"
QWEN3_DEFAULT_ROOT = Path(__file__).resolve().parents[1] / "external" / "tools" / "tts" / "qwen3-tts"
QWEN3_PACKAGE_DIR_NAME = "python"
QWEN3_DEFAULT_MODEL = "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice"
QWEN3_SAMPLE_RATE = 24000
QWEN3_LICENSE_NOTICE = (
    "Qwen3-TTS (Alibaba Qwen team) is released under Apache-2.0. Install it as an optional "
    "external local provider; generated model/cache files stay under external/tools."
)

QWEN3_VOICE_ROWS: tuple[dict[str, str], ...] = (
    {"id": "Sohee", "label": "Sohee - Korean", "lang_code": "Korean", "language": "Korean"},
    {"id": "Ono_Anna", "label": "Ono Anna - Japanese", "lang_code": "Japanese", "language": "Japanese"},
    {"id": "Ryan", "label": "Ryan - English", "lang_code": "English", "language": "English"},
    {"id": "Aiden", "label": "Aiden - English", "lang_code": "English", "language": "English"},
    {"id": "Vivian", "label": "Vivian - Chinese", "lang_code": "Chinese", "language": "Chinese"},
    {"id": "Serena", "label": "Serena - Chinese", "lang_code": "Chinese", "language": "Chinese"},
    {"id": "Uncle_Fu", "label": "Uncle Fu - Chinese", "lang_code": "Chinese", "language": "Chinese"},
    {"id": "Dylan", "label": "Dylan - Chinese (Beijing)", "lang_code": "Chinese", "language": "Chinese (Beijing)"},
    {"id": "Eric", "label": "Eric - Chinese (Sichuan)", "lang_code": "Chinese", "language": "Chinese (Sichuan)"},
)

QWEN3_LANGUAGE_NAMES: dict[str, str] = {
    "zh": "Chinese", "zh-cn": "Chinese", "zh-tw": "Chinese", "chinese": "Chinese",
    "en": "English", "en-us": "English", "en-gb": "English", "english": "English",
    "ja": "Japanese", "jp": "Japanese", "japanese": "Japanese",
    "ko": "Korean", "kr": "Korean", "korean": "Korean",
    "de": "German", "german": "German",
    "fr": "French", "french": "French",
    "ru": "Russian", "russian": "Russian",
    "pt": "Portuguese", "pt-br": "Portuguese", "portuguese": "Portuguese",
    "es": "Spanish", "spanish": "Spanish",
    "it": "Italian", "italian": "Italian",
    "auto": "Auto",
}


@dataclass(frozen=True)
class Qwen3InstallStatus:
    root: str
    exists: bool
    valid: bool
    package_path: str = ""
    python_path: str = ""
    cache_path: str = ""
    install_mode: str = ""
    version: str = ""
    voice_count: int = 0
    voice_names: tuple[str, ...] = ()
    missing: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "root": self.root,
            "exists": bool(self.exists),
            "valid": bool(self.valid),
            "package_path": self.package_path,
            "python_path": self.python_path,
            "cache_path": self.cache_path,
            "install_mode": self.install_mode,
            "version": self.version,
            "model_count": int(self.voice_count),
            "model_names": list(self.voice_names),
            "voice_count": int(self.voice_count),
            "voice_names": list(self.voice_names),
            "voice_rows": [dict(row) for row in QWEN3_VOICE_ROWS],
            "missing": list(self.missing),
        }


def _path_text(value: Any) -> str:
    return str(value or "").strip().strip('"')


def qwen3_default_root() -> Path:
    return QWEN3_DEFAULT_ROOT


def qwen3_package_path(root: str | Path | None = None) -> Path:
    base = Path(root).expanduser() if root else QWEN3_DEFAULT_ROOT
    return base / QWEN3_PACKAGE_DIR_NAME


def qwen3_venv_python_path(root: str | Path | None = None) -> Path:
    base = Path(root).expanduser() if root else QWEN3_DEFAULT_ROOT
    return base / ".venv" / "Scripts" / "python.exe"


def qwen3_venv_site_packages(root: str | Path | None = None) -> Path:
    base = Path(root).expanduser() if root else QWEN3_DEFAULT_ROOT
    return base / ".venv" / "Lib" / "site-packages"


def qwen3_cache_path(root: str | Path | None = None) -> Path:
    base = Path(root).expanduser() if root else QWEN3_DEFAULT_ROOT
    return base / "hf_cache"


def _candidate_root(env: Mapping[str, str] | None = None, root: str | Path | None = None) -> Path:
    if root not in ("", None):
        return Path(root).expanduser()
    source = env if env is not None else os.environ
    explicit = _path_text(source.get(QWEN3_ENV_ROOT) if source is not None else "")
    return Path(explicit).expanduser() if explicit else QWEN3_DEFAULT_ROOT


def _dist_version(package_dir: Path) -> str:
    try:
        for dist in sorted(package_dir.glob("qwen_tts-*.dist-info")):
            metadata = dist / "METADATA"
            if not metadata.exists():
                continue
            for line in metadata.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.lower().startswith("version:"):
                    return line.split(":", 1)[1].strip()
    except Exception:
        return ""
    return ""


def qwen3_root_status(root: str | Path | None = None, env: Mapping[str, str] | None = None) -> Qwen3InstallStatus:
    path = _candidate_root(env, root)
    package_dir = qwen3_package_path(path)
    venv_python = qwen3_venv_python_path(path)
    venv_packages = qwen3_venv_site_packages(path)
    cache_dir = qwen3_cache_path(path)
    missing: list[str] = []
    if not path.exists():
        missing.append("root")
    target_has_qwen3 = (package_dir / "qwen_tts").exists()
    target_has_soundfile = (package_dir / "soundfile.py").exists() or (package_dir / "soundfile").exists()
    venv_has_qwen3 = (venv_packages / "qwen_tts").exists()
    venv_has_soundfile = (venv_packages / "soundfile.py").exists() or (venv_packages / "soundfile").exists()
    has_target_runtime = package_dir.exists() and target_has_qwen3 and target_has_soundfile
    has_venv_runtime = venv_python.exists() and venv_has_qwen3 and venv_has_soundfile
    if not has_target_runtime and not has_venv_runtime:
        if not venv_python.exists() and not package_dir.exists():
            missing.append(".venv/Scripts/python.exe or python/")
    if not target_has_qwen3 and not venv_has_qwen3:
        missing.append("qwen-tts package")
    if not target_has_soundfile and not venv_has_soundfile:
        missing.append("soundfile package")
    valid = path.exists() and (has_target_runtime or has_venv_runtime)
    install_mode = "venv" if has_venv_runtime else ("target" if has_target_runtime else "")
    active_package_dir = venv_packages if has_venv_runtime else package_dir
    voices = tuple(row["id"] for row in QWEN3_VOICE_ROWS)
    return Qwen3InstallStatus(
        root=str(path),
        exists=path.exists(),
        valid=bool(valid),
        package_path=str(active_package_dir) if active_package_dir.exists() else "",
        python_path=str(venv_python) if venv_python.exists() else "",
        cache_path=str(cache_dir),
        install_mode=install_mode,
        version=_dist_version(active_package_dir) if active_package_dir.exists() else "",
        voice_count=len(voices) if valid else 0,
        voice_names=voices if valid else (),
        missing=tuple(missing),
    )


def qwen3_provider_status(env: Mapping[str, str] | None = None, root: str | Path | None = None) -> dict[str, Any]:
    status = qwen3_root_status(root, env)
    installed = bool(status.valid)
    setup_state = "ready" if installed else ("incomplete_install" if status.exists else "needs_install")
    reason = (
        f"Qwen3-TTS local runtime detected with {status.voice_count} selectable voice preset(s)."
        if installed
        else (
            "A partial Qwen3-TTS runtime was found; missing " + ", ".join(status.missing)
            if status.exists
            else "Qwen3-TTS local runtime is not installed under external/tools/tts/qwen3-tts."
        )
    )
    return {
        "schema": QWEN3_SCHEMA_VERSION,
        "provider_id": QWEN3_PROVIDER_ID,
        "label": "Qwen3-TTS",
        "kind": "tts",
        "configured": installed,
        "installed": installed,
        "available": installed,
        "setup_needed": not installed,
        "setup_state": setup_state,
        "requires_network": False,
        "local_first": True,
        "requires_server": False,
        "endpoint": "",
        "root": status.to_dict(),
        "reason": reason,
        "server_command": [],
        "supports": [
            "local_tts",
            "subtitle_to_voice",
            "ppt_narration",
            "character_narration",
            "multilingual_voiceover",
        ],
        "license": {
            "engine": "Qwen3-TTS",
            "license": "Apache-2.0",
            "notice": QWEN3_LICENSE_NOTICE,
            "bundle_policy": "optional_external_runtime",
        },
    }


def qwen3_install_plan(install_root: str | Path | None = None) -> dict[str, Any]:
    target = Path(install_root).expanduser() if install_root else QWEN3_DEFAULT_ROOT
    script = Path(__file__).resolve().parents[1] / "tools" / "install_qwen3_tts.py"
    return {
        "schema": QWEN3_SCHEMA_VERSION,
        "provider_id": QWEN3_PROVIDER_ID,
        "title": "Install Qwen3-TTS local TTS",
        "target_root": str(target),
        "requires_network": True,
        "requires_user_consent": True,
        "estimated_download": "Several GB (torch stack plus the Qwen3-TTS model snapshot).",
        "license_notice": QWEN3_LICENSE_NOTICE,
        "source": {
            "engine": "Qwen3-TTS",
            "repository": "https://github.com/QwenLM/Qwen3-TTS",
            "model": "https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice",
        },
        "steps": [
            {
                "id": "choose_location",
                "label": "Use external/tools/tts/qwen3-tts",
                "description": "Keep the runtime outside the source tree and out of public distribution commits.",
            },
            {
                "id": "install_python_packages",
                "label": "Install Qwen3-TTS packages",
                "description": "Create external/tools/tts/qwen3-tts/.venv with Python 3.12 and install qwen-tts and soundfile.",
            },
            {
                "id": "warmup_optional",
                "label": "Warm up model cache",
                "description": "Optionally download the model snapshot so files are cached under external/tools/tts/qwen3-tts/hf_cache.",
            },
            {
                "id": "select_voice",
                "label": "Select provider and voice",
                "description": "Choose Qwen3-TTS in Voice Lab, then pick a voice preset such as Sohee or Ono_Anna.",
            },
        ],
        "commands": {
            "install": [sys.executable, str(script), "--target", str(target)],
            "install_and_warmup": [sys.executable, str(script), "--target", str(target), "--warmup"],
        },
        "ui_copy": {
            "primary": "Install Qwen3-TTS",
            "secondary": "Connect existing Qwen3-TTS",
            "safe_default": "Packages and downloaded model cache stay under external/tools on this machine.",
            "why": "Default local multilingual voice engine (Korean, Japanese, English, Chinese and more).",
        },
        "actions_after_install": [
            {"action": "tts.provider.select", "params": {"provider_id": QWEN3_PROVIDER_ID}},
            {"action": "tts.provider.status", "params": {"provider_id": QWEN3_PROVIDER_ID}},
        ],
    }


def qwen3_install_execution_gate(install_root: str | Path | None = None) -> dict[str, Any]:
    plan = qwen3_install_plan(install_root)
    return {
        "schema": QWEN3_SCHEMA_VERSION,
        "ready_to_execute": True,
        "requires_confirmation": True,
        "destructive": False,
        "network_download": True,
        "long_running": True,
        "title": "Confirm Qwen3-TTS local TTS installation",
        "message": (
            "This will download optional Qwen3-TTS packages into external/tools/tts/qwen3-tts. "
            "It does not modify existing projects or bundle model files into Git."
        ),
        "plan": plan,
    }


def connect_installed_qwen3(root_path: str | Path) -> dict[str, Any]:
    status = qwen3_root_status(root_path)
    if not status.valid:
        return {
            "schema": QWEN3_SCHEMA_VERSION,
            "ok": False,
            "connected": False,
            "status": status.to_dict(),
            "error": "Selected folder is not a complete Qwen3-TTS runtime.",
            "missing": list(status.missing),
        }
    return {
        "schema": QWEN3_SCHEMA_VERSION,
        "ok": True,
        "connected": True,
        "status": status.to_dict(),
    }


def qwen3_voice_rows() -> list[dict[str, str]]:
    return [dict(row) for row in QWEN3_VOICE_ROWS]


def qwen3_language_code_for_voice(voice: str, *, language: str = "") -> str:
    requested = str(language or "").strip().casefold()
    if requested in QWEN3_LANGUAGE_NAMES:
        return QWEN3_LANGUAGE_NAMES[requested]
    return "Auto"


def qwen3_model_id(env: Mapping[str, str] | None = None) -> str:
    source = env if env is not None else os.environ
    return _path_text(source.get(QWEN3_ENV_MODEL) if source is not None else "") or QWEN3_DEFAULT_MODEL


def synthesize_qwen3_voice(
    *,
    text: str,
    output_path: str | Path,
    voice: str = "Sohee",
    language: str = "",
    speed: float = 1.0,
    root: str | Path | None = None,
    timeout_s: float = 600.0,
    instruct: str = "",
) -> VoiceSynthesisResult:
    body_text = str(text or "").strip()
    if not body_text:
        raise ValueError("TTS text is empty")
    selected_voice = str(voice or "Sohee").strip() or "Sohee"
    install_status = qwen3_root_status(root)
    if not install_status.valid:
        raise RuntimeError(
            "Qwen3-TTS runtime is not installed. Use Voice Lab > Engine > Qwen3-TTS > Install first. "
            f"Missing: {', '.join(install_status.missing)}"
        )
    out = Path(output_path).expanduser()
    if not out.is_absolute():
        out = out.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    language_name = qwen3_language_code_for_voice(selected_voice, language=language)
    python_exe = install_status.python_path or sys.executable
    helper = Path(__file__).resolve().parents[1] / "tools" / "qwen3_tts_synthesize.py"
    command = [
        python_exe,
        str(helper),
        "--root",
        install_status.root,
        "--output",
        str(out),
        "--voice",
        selected_voice,
        "--language",
        language_name,
        "--model",
        qwen3_model_id(),
        "--text",
        body_text,
    ]
    if str(instruct or "").strip():
        command += ["--instruct", str(instruct).strip()]
    env = dict(os.environ)
    env["HF_HOME"] = install_status.cache_path
    env["XDG_CACHE_HOME"] = install_status.cache_path
    try:
        completed = subprocess.run(
            command,
            cwd=install_status.root,
            env=env,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=max(1.0, float(timeout_s or 600.0)),
            check=False,
        )
    except Exception as exc:
        raise RuntimeError(f"Qwen3-TTS subprocess failed to start: {exc}") from exc
    if completed.returncode != 0:
        details = (completed.stderr or completed.stdout or "").strip()
        raise RuntimeError(f"Qwen3-TTS synthesis failed: {details}")
    byte_count = out.stat().st_size if out.exists() else 0
    duration_ms = 0
    try:
        from app.audio_tracks import probe_audio_duration_ms

        duration_ms = int(probe_audio_duration_ms(out) or 0)
    except Exception:
        duration_ms = 0
    return VoiceSynthesisResult(
        path=out.resolve(),
        byte_count=int(byte_count),
        duration_ms=max(0, int(duration_ms)),
        endpoint=str(install_status.root),
        model_name=selected_voice,
    )


def write_qwen3_install_manifest(root: str | Path, payload: Mapping[str, Any]) -> Path:
    target = Path(root).expanduser()
    target.mkdir(parents=True, exist_ok=True)
    manifest = target / "install_manifest.json"
    manifest.write_text(json.dumps(dict(payload), indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


__all__ = [
    "QWEN3_DEFAULT_ROOT",
    "QWEN3_ENV_ROOT",
    "QWEN3_PROVIDER_ID",
    "QWEN3_SCHEMA_VERSION",
    "connect_installed_qwen3",
    "qwen3_cache_path",
    "qwen3_default_root",
    "qwen3_install_execution_gate",
    "qwen3_install_plan",
    "qwen3_language_code_for_voice",
    "qwen3_model_id",
    "qwen3_package_path",
    "qwen3_provider_status",
    "qwen3_root_status",
    "qwen3_venv_python_path",
    "qwen3_voice_rows",
    "synthesize_qwen3_voice",
    "write_qwen3_install_manifest",
]
