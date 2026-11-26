import sys
import time
import wave
from pathlib import Path
import numpy as np

WAVE_BLOCKS = "▁▂▃▄▅▆▇█"


def render_wave_bar(rms: float, threshold: float = 0.015, width: int = 12) -> str:
    """Render a terminal voice-wave indicator and VAD status from audio RMS energy."""
    level = min(1.0, rms / max(threshold * 4.0, 1e-6))
    active_bars = int(round(level * width))
    bars = []
    for i in range(width):
        if i < active_bars:
            idx = min(len(WAVE_BLOCKS) - 1, max(1, int((i + 1) / width * len(WAVE_BLOCKS))))
            bars.append(WAVE_BLOCKS[idx])
        else:
            bars.append(WAVE_BLOCKS[0])
    wave_str = "".join(bars)
    if rms >= threshold:
        return f"[MIC: VOICE DETECTED] {wave_str} (OK)"
    return f"[MIC: LISTENING     ] {wave_str} (...)"


def record_with_wave_meter(
    output_path: str = "./output_audio/mic_input.wav",
    sample_rate: int = 16000,
    threshold: float = 0.015,
    silence_timeout: float = 1.8,
    max_seconds: float = 12.0,
) -> str:
    """Record 16kHz mono audio with live terminal wave animation and auto-stop VAD."""
    import sounddevice as sd

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    frames: list[np.ndarray] = []
    speech_started = False
    last_voice_time = time.monotonic()
    start_time = last_voice_time

    def callback(indata: np.ndarray, _frames: int, _time_info, _status) -> None:
        nonlocal speech_started, last_voice_time
        chunk = indata.copy()
        frames.append(chunk)
        rms = float(np.sqrt(np.mean(np.square(chunk))))
        if rms >= threshold:
            speech_started = True
            last_voice_time = time.monotonic()
        print(f"\r{render_wave_bar(rms, threshold)}", end="", flush=True)

    print("Mic active. Speak now...")
    with sd.InputStream(samplerate=sample_rate, channels=1, dtype="float32", callback=callback):
        while True:
            now = time.monotonic()
            if speech_started and (now - last_voice_time) >= silence_timeout:
                break
            if (now - start_time) >= max_seconds:
                break
            time.sleep(0.05)

    print("\r[MIC: CAPTURE DONE  ] Audio saved.                    ")
    audio_data = np.concatenate(frames, axis=0) if frames else np.zeros((sample_rate, 1), dtype="float32")
    pcm16 = np.clip(audio_data * 32767.0, -32768, 32767).astype(np.int16)

    with wave.open(str(out), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm16.tobytes())

    return str(out)


def play_wav(audio_path: str) -> bool:
    """Play a valid WAV file hands-free; skip mock stubs safely."""
    path = Path(audio_path)
    if not path.is_file() or path.read_bytes() == b"RIFF_MOCK_WAV":
        return False
    if sys.platform == "win32":
        import winsound

        winsound.PlaySound(str(path), winsound.SND_FILENAME)
        return True
    return False
