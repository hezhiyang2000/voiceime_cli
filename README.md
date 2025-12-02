# VoiceIME-CLI

TCP-socket-singleton voice recorder and transcriber designed for IME-style hotkey toggling.

## How it works
- First launch binds the port (default `65432`), starts recording, and waits for a STOP signal.
- Second launch (while the port is busy) connects and sends `STOP`, ending the recording and triggering transcription + paste.
- Audio is saved to a temp wav, sent to Whisper (`/audio/transcriptions`), copied to the clipboard, and pasted with a modifier+V.

## Quick start (with devenv + uv)
```bash
devenv shell              # brings uv + python + .venv (first time creates .venv and installs deps)
python voiceime_cli.py    # start recording
python voiceime_cli.py    # in a new hotkey call -> sends STOP, transcribes, pastes
```
If requirements change later, run `devenv run sync` inside the shell to resync dependencies.
If you prefer not to use devenv: `python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`.

## Configuration (config.toml)
Edit `config.toml` (or pass `-c /path/to/config.toml`):
```toml
[server]
host = "127.0.0.1"
port = 65432

[recording]
sample_rate = 16000
chunk_size = 1024
channels = 1
min_seconds = 0.5

[api]
api_key = "YOUR_API_KEY"           # required
api_base = "https://api.openai.com/v1"
api_timeout = 10

[behavior]
beep = true
clipboard = true
type_keys = true
```

## Platform notes
- Paste hotkey uses `Command+V` on macOS, `Ctrl+V` elsewhere.
- Requires microphone access; grant permission on macOS the first time.
- Very short recordings (< min seconds) are discarded as misfires.

## Building a single binary
```bash
pyinstaller --onefile voiceime_cli.py
```
The generated executable preserves the same client/server behavior.

## Error handling
- If transcription fails, an `[API Error] ...` message is copied (if enabled).
- Socket bind errors other than "in use" are printed and exit the program.
