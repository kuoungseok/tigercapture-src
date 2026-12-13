"""Install the optional Qwen3-TTS runtime under external/tools.

This script intentionally installs into a target directory instead of the app
venv so the editor can keep Qwen3-TTS as an optional local provider.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from datetime import datetime, timezone


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TARGET = ROOT / "external" / "tools" / "tts" / "qwen3-tts"
DEFAULT_MODEL = "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice"


def _run(command: list[str], *, env: dict[str, str] | None = None) -> None:
    print("+", " ".join(command), flush=True)
    subprocess.check_call(command, env=env)


def _write_manifest(target: Path, payload: dict[str, object]) -> Path:
    target.mkdir(parents=True, exist_ok=True)
    manifest = target / "install_manifest.json"
    manifest.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def _download_model(target: Path, model: str, env: dict[str, str]) -> str:
    venv_python = target / ".venv" / "Scripts" / "python.exe"
    python = venv_python if venv_python.exists() else Path(sys.executable)
    code = (
        "from huggingface_hub import snapshot_download; "
        f"print(snapshot_download({model!r}))"
    )
    _run([str(python), "-c", code], env=env)
    return model


def main() -> int:
    parser = argparse.ArgumentParser(description="Install Qwen3-TTS into external/tools/tts/qwen3-tts")
    parser.add_argument("--target", default=str(DEFAULT_TARGET), help="Runtime target folder")
    parser.add_argument("--warmup", action="store_true", help="Download the model snapshot into the hf_cache")
    parser.add_argument("--model", default=os.environ.get("TIGERCAPTURE_QWEN3_TTS_MODEL") or DEFAULT_MODEL, help="Model id to cache")
    parser.add_argument("--target-packages", action="store_true", help="Install into target/python instead of an external venv")
    args = parser.parse_args()

    target = Path(args.target).expanduser().resolve()
    package_dir = target / "python"
    venv_dir = target / ".venv"
    venv_python = venv_dir / "Scripts" / "python.exe"
    cache_dir = target / "pip_cache"
    hf_cache = target / "hf_cache"
    target.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)
    hf_cache.mkdir(parents=True, exist_ok=True)

    packages = ["qwen-tts", "soundfile"]

    env = dict(os.environ)
    env["PIP_CACHE_DIR"] = str(cache_dir)
    env["HF_HOME"] = str(hf_cache)
    env["XDG_CACHE_HOME"] = str(hf_cache)
    install_mode = "venv"
    uv = shutil.which("uv")
    if args.target_packages:
        package_dir.mkdir(parents=True, exist_ok=True)
        install_mode = "target"
        pip_command = [sys.executable, "-m", "pip", "install", "-U", "--target", str(package_dir), *packages]
    else:
        if uv and not venv_python.exists():
            _run([uv, "venv", str(venv_dir), "--python", "3.12"], env=env)
        if not venv_python.exists():
            _run([sys.executable, "-m", "venv", str(venv_dir)], env=env)
        if uv:
            pip_command = [uv, "pip", "install", "--python", str(venv_python), *packages]
        else:
            _run([str(venv_python), "-m", "ensurepip", "--upgrade"], env=env)
            pip_command = [str(venv_python), "-m", "pip", "install", "-U", *packages]
    # PyPI torch on Windows is CPU-only; preinstall the CUDA build so the 1.7B model runs on GPU.
    torch_index = os.environ.get("TIGERCAPTURE_QWEN3_TTS_TORCH_INDEX", "https://download.pytorch.org/whl/cu128").strip()
    if torch_index and torch_index.lower() != "cpu":
        _run([*pip_command[: -len(packages)], "torch", "torchaudio", "--index-url", torch_index], env=env)
    _run(pip_command, env=env)

    model_cached = ""
    if args.warmup:
        model_cached = _download_model(target, str(args.model or DEFAULT_MODEL), env)

    manifest = _write_manifest(
        target,
        {
            "schema": "tigercapture.qwen3_tts_install_manifest.v1",
            "installed_at": datetime.now(timezone.utc).isoformat(),
            "target": str(target),
            "package_dir": str(package_dir),
            "venv_dir": str(venv_dir),
            "venv_python": str(venv_python),
            "hf_cache": str(hf_cache),
            "install_mode": install_mode,
            "packages": packages,
            "model": str(args.model or DEFAULT_MODEL),
            "model_cached": model_cached,
        },
    )
    print(f"Installed Qwen3-TTS runtime manifest: {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
