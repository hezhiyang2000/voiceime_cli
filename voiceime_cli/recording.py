import threading
import time
import wave
from typing import List, Optional

import pyaudio


class RecorderThread(threading.Thread):
    def __init__(self, sample_rate: int, chunk: int, channels: int, stop_event: threading.Event) -> None:
        super().__init__(daemon=True)
        self.sample_rate = sample_rate
        self.chunk = chunk
        self.channels = channels
        self.stop_event = stop_event
        self.frames: List[bytes] = []
        self.duration = 0.0
        self.error: Optional[str] = None

    def run(self) -> None:
        pa = pyaudio.PyAudio()
        stream = None
        start_time = time.time()
        try:
            stream = pa.open(
                format=pyaudio.paInt16,
                channels=self.channels,
                rate=self.sample_rate,
                input=True,
                frames_per_buffer=self.chunk,
            )
            while not self.stop_event.is_set():
                data = stream.read(self.chunk, exception_on_overflow=False)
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


def save_wav(sample_rate: int, channels: int, frames: List[bytes]) -> str:
    import tempfile

    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
    temp_file.close()
    with wave.open(temp_file.name, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)  # 16-bit
        wf.setframerate(sample_rate)
        wf.writeframes(b"".join(frames))
    return temp_file.name
