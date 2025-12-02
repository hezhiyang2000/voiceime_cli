#!/usr/bin/env python3
"""
VoiceIME-CLI: signal-controlled voice recorder and multimodal transcriber.
"""

import argparse
import os
import signal
import sys
import threading
import time
from pathlib import Path
from typing import Any, Dict, Optional

import tomllib  # Python 3.11+
from platformdirs import PlatformDirs

from voiceime_cli.recording import RecorderThread, save_wav
from voiceime_cli.transcriber import transcribe_with_chat


class Config:
    def __init__(self, path: Path) -> None:
        config = load_config(path)
        recording = config.get("recording", {})
        api = config.get("api", {})
        behavior = config.get("behavior", {})

        self.sample_rate = int(recording.get("sample_rate", 16000))
        self.chunk = int(recording.get("chunk_size", 1024))
        self.channels = int(recording.get("channels", 1))
        self.min_seconds = float(recording.get("min_seconds", 0.5))

        self.api_key = api.get("api_key", "")
        self.api_base = api.get("api_base", "https://api.openai.com/v1")
        self.api_timeout = float(api.get("api_timeout", 10))
        self.model = api.get("model", "")
        self.prompt = api.get("prompt", "请转写这段语音，并输出通顺中文。")

        self.beep = bool(behavior.get("beep", True))
        self.play_feedback = self.beep
        self.debug = bool(behavior.get("debug", False))


def load_config(path: Path) -> Dict[str, Any]:
    cfg_path = path.expanduser()
    if not cfg_path.exists():
        print(f"[VoiceIME] Config file not found: {cfg_path}", file=sys.stderr)
        sys.exit(1)
    try:
        with cfg_path.open("rb") as f:
            return tomllib.load(f)
    except Exception as exc:  # noqa: BLE001
        print(f"[VoiceIME] Failed to read config: {exc}", file=sys.stderr)
        sys.exit(1)


def beep() -> None:
    try:
        sys.stdout.write("\a")
        sys.stdout.flush()
    except Exception:
        pass


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="VoiceIME-CLI (signal-controlled).")
    parser.add_argument(
        "-c",
        "--config",
        default=None,
        help="Path to TOML config file (default: XDG/app dirs fallback)",
    )
    return parser.parse_args()


def resolve_config_path(arg_path: Optional[str]) -> Path:
    """Resolve config path with priority: CLI arg -> XDG/AppDirs -> ./config.toml."""
    if arg_path:
        return Path(arg_path).expanduser()
    dirs = PlatformDirs("voiceime-cli", "voiceime-cli")
    candidates = [
        Path(dirs.user_config_dir) / "config.toml",
        Path.cwd() / "config.toml",
    ]
    for p in candidates:
        if p.exists():
            return p
    # fallback to first candidate (XDG) even if missing
    return candidates[0]


def main() -> int:
    args = parse_args()
    cfg_path = resolve_config_path(args.config)
    cfg = Config(cfg_path)

    def debug_print(msg: str) -> None:
        if cfg.debug:
            print(msg)

    stop_event = threading.Event()

    def handle_stop(signum, frame) -> None:  # type: ignore[override]
        stop_event.set()

    signal.signal(signal.SIGINT, handle_stop)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, handle_stop)

    recorder = RecorderThread(cfg.sample_rate, cfg.chunk, cfg.channels, stop_event)
    if cfg.play_feedback:
        beep()
    recorder.start()
    debug_print("[VoiceIME] Recording started.")
    if hasattr(os, "getpid"):
        debug_print(f"[VoiceIME] Send Ctrl+C or kill -TERM {os.getpid()} to stop.")

    try:
        while not stop_event.is_set():
            time.sleep(0.1)
    except KeyboardInterrupt:
        stop_event.set()

    recorder.join()
    if cfg.play_feedback:
        beep()

    if recorder.error:
        print(recorder.error, file=sys.stderr)
        return 1

    if recorder.duration < cfg.min_seconds or not recorder.frames:
        print(f"[VoiceIME] Recording too short ({recorder.duration:.2f}s). Nothing sent.", file=sys.stderr)
        return 0

    wav_path = save_wav(cfg.sample_rate, cfg.channels, recorder.frames)
    debug_print(f"[VoiceIME] Saved audio to {wav_path}")

    text, err = transcribe_with_chat(
        api_key=cfg.api_key,
        api_base=cfg.api_base,
        model=cfg.model,
        prompt=cfg.prompt,
        wav_path=wav_path,
        timeout=cfg.api_timeout,
    )

    try:
        os.remove(wav_path)
    except OSError:
        pass

    if err:
        print(f"[VoiceIME] {err}", file=sys.stderr)
        return 1

    sys.stdout.write(text or "")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
