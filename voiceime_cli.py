#!/usr/bin/env python3
"""
VoiceIME-CLI: single-instance TCP-triggered voice recorder and transcriber.

Behavior:
- First launch binds a TCP port and becomes the recorder server.
- Subsequent launches connect to that port and send STOP to end recording.
"""

import argparse
import os
import platform
import socket
import sys
import tempfile
import threading
import time
import wave
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:
    try:
        import tomli as tomllib  # type: ignore
    except ImportError:
        print("Missing dependency: tomli. Install with 'pip install tomli'.")
        sys.exit(1)

try:
    import requests
except ImportError:
    print("Missing dependency: requests. Install with 'pip install requests'.")
    sys.exit(1)

try:
    import pyaudio
except ImportError:
    print("Missing dependency: pyaudio. Install with 'pip install pyaudio'.")
    sys.exit(1)

try:
    import pyperclip
except ImportError:
    print("Missing dependency: pyperclip. Install with 'pip install pyperclip'.")
    sys.exit(1)

try:
    import pyautogui
except ImportError:
    print("Missing dependency: pyautogui. Install with 'pip install pyautogui'.")
    sys.exit(1)


class Config:
    def __init__(self, path: Path) -> None:
        self.path = path
        config = load_config(path)
        server = config.get("server", {})
        recording = config.get("recording", {})
        api = config.get("api", {})
        behavior = config.get("behavior", {})

        self.host = str(server.get("host", "127.0.0.1"))
        self.port = int(server.get("port", 65432))

        self.sample_rate = int(recording.get("sample_rate", 16000))
        self.chunk = int(recording.get("chunk_size", 1024))
        self.channels = int(recording.get("channels", 1))
        self.min_seconds = float(recording.get("min_seconds", 0.5))

        self.api_key = api.get("api_key")
        self.api_base = api.get("api_base", "https://api.openai.com/v1")
        self.api_timeout = float(api.get("api_timeout", 10))

        self.beep = bool(behavior.get("beep", True))
        self.play_feedback = self.beep
        self.use_clipboard = bool(behavior.get("clipboard", True))
        self.use_typing = bool(behavior.get("type_keys", True))


def load_config(path: Path) -> Dict[str, Any]:
    cfg_path = path.expanduser()
    if not cfg_path.exists():
        print(f"[VoiceIME] Config file not found: {cfg_path}")
        sys.exit(1)
    try:
        with cfg_path.open("rb") as f:
            return tomllib.load(f)
    except Exception as exc:  # noqa: BLE001
        print(f"[VoiceIME] Failed to read config: {exc}")
        sys.exit(1)


def beep() -> None:
    """Simple console bell as lightweight feedback."""
    try:
        sys.stdout.write("\a")
        sys.stdout.flush()
    except Exception:
        pass


class RecorderThread(threading.Thread):
    def __init__(self, cfg: Config, stop_event: threading.Event) -> None:
        super().__init__(daemon=True)
        self.cfg = cfg
        self.stop_event = stop_event
        self.frames = []
        self.duration = 0.0
        self.error: Optional[str] = None

    def run(self) -> None:
        pa = pyaudio.PyAudio()
        stream = None
        start_time = time.time()
        try:
            stream = pa.open(
                format=pyaudio.paInt16,
                channels=self.cfg.channels,
                rate=self.cfg.sample_rate,
                input=True,
                frames_per_buffer=self.cfg.chunk,
            )
            while not self.stop_event.is_set():
                data = stream.read(self.cfg.chunk, exception_on_overflow=False)
                self.frames.append(data)
        except Exception as exc:
            self.error = f"Recording error: {exc}"
        finally:
            self.duration = time.time() - start_time
            if stream is not None:
                try:
                    stream.stop_stream()
                    stream.close()
                except Exception:
                    pass
            pa.terminate()


def save_wav(cfg: Config, frames: list) -> str:
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
    temp_file.close()
    with wave.open(temp_file.name, "wb") as wf:
        wf.setnchannels(cfg.channels)
        wf.setsampwidth(2)  # 16-bit
        wf.setframerate(cfg.sample_rate)
        wf.writeframes(b"".join(frames))
    return temp_file.name


def transcribe(cfg: Config, wav_path: str) -> Tuple[Optional[str], Optional[str]]:
    if not cfg.api_key or cfg.api_key == "YOUR_API_KEY":
        return None, "Missing api.api_key in config."
    url = cfg.api_base.rstrip("/") + "/audio/transcriptions"
    headers = {"Authorization": f"Bearer {cfg.api_key}"}
    data = {"model": "whisper-1", "response_format": "json"}
    try:
        with open(wav_path, "rb") as audio_file:
            files = {"file": (os.path.basename(wav_path), audio_file, "audio/wav")}
            resp = requests.post(url, headers=headers, files=files, data=data, timeout=cfg.api_timeout)
        resp.raise_for_status()
        payload = resp.json()
        text = payload.get("text")
        if text is None:
            return None, "No text field in response."
        return text.strip(), None
    except requests.exceptions.RequestException as exc:
        return None, f"API request failed: {exc}"
    except ValueError:
        return None, "Failed to parse API response."


def send_stop(host: str, port: int) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
        client.settimeout(1.5)
        try:
            client.connect((host, port))
            client.sendall(b"STOP")
        except OSError as exc:
            print(f"Failed to send STOP: {exc}")


def run_server(cfg: Config, server_socket: socket.socket) -> int:
    stop_event = threading.Event()
    server_socket.settimeout(0.5)
    recorder = RecorderThread(cfg, stop_event)

    if cfg.play_feedback:
        beep()
    recorder.start()

    print(f"[VoiceIME] Recording... Press hotkey again to stop. Listening on {cfg.host}:{cfg.port}")
    try:
        while not stop_event.is_set():
            try:
                conn, _ = server_socket.accept()
            except socket.timeout:
                continue
            except KeyboardInterrupt:
                stop_event.set()
                break
            with conn:
                data = conn.recv(16)
                if data.strip() == b"STOP":
                    stop_event.set()
    except KeyboardInterrupt:
        stop_event.set()
    finally:
        server_socket.close()

    recorder.join()
    if cfg.play_feedback:
        beep()

    if recorder.error:
        print(recorder.error)
        return 1

    if recorder.duration < cfg.min_seconds or not recorder.frames:
        print(f"[VoiceIME] Recording too short ({recorder.duration:.2f}s). Nothing sent.")
        return 0

    wav_path = save_wav(cfg, recorder.frames)
    print(f"[VoiceIME] Saved audio to {wav_path}")

    text, err = transcribe(cfg, wav_path)
    try:
        os.remove(wav_path)
    except OSError:
        pass

    if err:
        print(f"[VoiceIME] {err}")
        if cfg.use_clipboard:
            try:
                pyperclip.copy(f"[API Error] {err}")
            except Exception:
                pass
        return 1

    text = text or ""
    print(f"[VoiceIME] Result: {text}")

    if cfg.use_clipboard:
        try:
            pyperclip.copy(text)
        except Exception as exc:
            print(f"[VoiceIME] Clipboard failed: {exc}")

    if cfg.use_typing:
        hotkey = "command" if platform.system().lower() == "darwin" else "ctrl"
        try:
            pyautogui.hotkey(hotkey, "v")
        except Exception as exc:
            print(f"[VoiceIME] Typing failed: {exc}")

    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="VoiceIME-CLI recorder/transcriber.")
    parser.add_argument(
        "-c",
        "--config",
        default="config.toml",
        help="Path to TOML config file (default: config.toml)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    cfg_path = Path(args.config)
    cfg = Config(cfg_path)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server_socket:
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            server_socket.bind((cfg.host, cfg.port))
        except OSError as exc:
            if exc.errno in (98, 48, 10048):  # Address in use (Linux/Mac/Windows)
                send_stop(cfg.host, cfg.port)
                print(f"[VoiceIME] Sent STOP to existing recorder at {cfg.host}:{cfg.port}")
                return 0
            print(f"[VoiceIME] Failed to bind socket: {exc}")
            return 1

        server_socket.listen(1)
        return run_server(cfg, server_socket)


if __name__ == "__main__":
    sys.exit(main())
