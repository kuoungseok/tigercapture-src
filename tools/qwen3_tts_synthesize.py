"""Subprocess helper for the optional Qwen3-TTS external runtime."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys


def main() -> int:
    parser = argparse.ArgumentParser(description="Synthesize one WAV with Qwen3-TTS")
    parser.add_argument("--root", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--voice", default="Sohee")
    parser.add_argument("--language", default="Auto")
    parser.add_argument("--model", default="Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice")
    parser.add_argument("--instruct", default="")
    parser.add_argument("--text", required=True)
    args = parser.parse_args()

    root = Path(args.root).expanduser().resolve()
    target_packages = root / "python"
    if target_packages.exists():
        sys.path.insert(0, str(target_packages))
    cache = root / "hf_cache"
    cache.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("HF_HOME", str(cache))
    os.environ.setdefault("XDG_CACHE_HOME", str(cache))

    import soundfile as sf
    import torch
    from qwen_tts import Qwen3TTSModel

    use_cuda = bool(torch.cuda.is_available())
    model = Qwen3TTSModel.from_pretrained(
        str(args.model),
        device_map="cuda:0" if use_cuda else "cpu",
        dtype=torch.bfloat16 if use_cuda else torch.float32,
    )
    kwargs = {
        "text": str(args.text or ""),
        "language": str(args.language or "Auto"),
        "speaker": str(args.voice or "Sohee"),
    }
    if str(args.instruct or "").strip():
        kwargs["instruct"] = str(args.instruct).strip()
    wavs, sample_rate = model.generate_custom_voice(**kwargs)
    output = Path(args.output).expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(output), wavs[0], int(sample_rate))
    print(str(output))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
