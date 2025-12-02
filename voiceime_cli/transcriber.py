import base64
from typing import Optional, Tuple

from openai import OpenAI


def transcribe_with_chat(
    api_key: str,
    api_base: str,
    model: str,
    prompt: str,
    wav_path: str,
    timeout: float,
) -> Tuple[Optional[str], Optional[str]]:
    """Send audio as data URI via chat-completions to a multimodal model."""
    if not api_key:
        return None, "Missing api_key"
    if not model:
        return None, "Missing model"
    try:
        client = OpenAI(api_key=api_key, base_url=api_base, timeout=timeout)
        with open(wav_path, "rb") as audio_file:
            audio_b64 = base64.b64encode(audio_file.read()).decode()
        data_uri = f"data:audio/wav;base64,{audio_b64}"
        messages = [
            {"role": "system", "content": [{"type": "text", "text": prompt}]},
            {"role": "user", "content": [{"type": "audio_url", "audio_url": {"url": data_uri}}]},
        ]
        resp = client.chat.completions.create(model=model, messages=messages, stream=False)
        text = resp.choices[0].message.content
        return (text or "").strip(), None
    except Exception as exc:  # noqa: BLE001
        return None, f"Chat audio request failed: {exc}"
