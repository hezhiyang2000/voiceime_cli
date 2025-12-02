# VoiceIME-CLI

Signal-controlled voice recorder and transcriber。依赖 uv 进行包管理，输出仅写入 stdout。仅支持多模态对话模型（audio_url）转写（如 Qwen3 Omni）。

## How it works
- 启动即刻开始录音。
- 通过发送信号停止录音并转写：`kill -USR1 <pid>`（或 Ctrl+C）。
- 音频存临时 wav，使用配置中的多模态模型（chat-completions + audio_url）转写，结果打印到 stdout。

## Quick start (uv + devenv)
```bash
devenv shell               # 进入含 uv 的开发环境，提供 gcc/portaudio 以编译 PyAudio
uv sync                    # 安装依赖到 .venv（首次会下载 Python 3.14）
uv run python -m voiceime_cli   # 启动录音，打印 PID
kill -USR1 <PID>                # 发送信号停止并转写（无 SIGUSR1 可用 Ctrl+C）
```
If requirements change later, run `uv sync` 重新安装更新的依赖。
若不使用 devenv，可手工安装 portaudio 开发包与编译器，再运行 `uv sync`。
无图形环境下无依赖问题（已移除模拟按键/粘贴逻辑）。

## Configuration (config.toml)
Edit `config.toml` (或传 `-c /path/to/config.toml`；未指定时自动查找以下路径并取首个存在者)：
- Linux: `$XDG_CONFIG_HOME/voiceime-cli/config.toml` 或 `~/.config/voiceime-cli/config.toml`
- macOS: `~/Library/Application Support/voiceime-cli/config.toml`
- Windows: `%APPDATA%\\voiceime-cli\\config.toml`
- 备选：当前工作目录下的 `config.toml`
```toml
[recording]
sample_rate = 16000
chunk_size = 1024
channels = 1
min_seconds = 0.5

[api]
api_key = "YOUR_API_KEY"           # required
api_base = "https://api.siliconflow.cn/v1"
api_timeout = 10
model = "Qwen/Qwen3-Omni-30B-A3B-Instruct"   # 多模态对话模型，支持 audio_url
prompt = "请转写这段语音，并输出通顺中文。"

[behavior]
beep = true
```

## Platform notes
- Requires microphone access; grant permission on macOS the first time.
- Very short recordings (< min seconds) are discarded as misfires.

## Building a single binary
```bash
pyinstaller --onefile -m voiceime_cli
```
