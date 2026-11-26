import base64
import os
import time
from pathlib import Path
import requests
from dotenv import load_dotenv

load_dotenv()

SARVAM_STT_URL = "https://api.sarvam.ai/speech-to-text"
SARVAM_TTS_URL = "https://api.sarvam.ai/text-to-speech"
RETRYABLE_STATUS_CODES = {429, 503}


class SarvamVoiceClient:
    """Mock-first Sarvam AI client with exponential backoff for 429/503 responses."""

    def __init__(self, max_retries: int = 3, base_delay: float = 1.0) -> None:
        self.app_env = os.getenv("APP_ENV", "mock").strip().lower()
        self.api_key = os.getenv("SARVAM_API_KEY", "").strip()
        self.max_retries = max_retries
        self.base_delay = base_delay

    def _headers(self) -> dict[str, str]:
        if not self.api_key or self.api_key == "your_sarvam_api_key_here":
            raise RuntimeError("Missing valid SARVAM_API_KEY in ./.env for live mode.")
        return {"api-subscription-key": self.api_key}

    def _post_with_backoff(self, url: str, **kwargs) -> requests.Response:
        for attempt in range(self.max_retries + 1):
            response = requests.post(url, headers=self._headers(), timeout=30, **kwargs)
            if response.status_code not in RETRYABLE_STATUS_CODES:
                if response.status_code >= 400:
                    raise RuntimeError(f"Sarvam API {response.status_code}: {response.text}")
                return response
            if attempt < self.max_retries:
                time.sleep(self.base_delay * (2**attempt))
        raise RuntimeError(f"Sarvam API {response.status_code}: {response.text}")

    def speech_to_text(self, audio_path: str, language_code: str = "unknown") -> str:
        """Transcribe audio via Saaras ASR, or return a safe mock transcript in mock mode."""
        if self.app_env == "mock":
            print(f"[MOCK MODE] Skipping live Sarvam ASR for {audio_path}. Set APP_ENV=live in ./.env for real transcription.")
            return "Ramesh ne 500 diye aur Suresh ke khate mein dedh sau udhar likho"

        path = Path(audio_path)
        if not path.is_file():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

        with path.open("rb") as audio_file:
            response = self._post_with_backoff(
                SARVAM_STT_URL,
                files={"file": (path.name, audio_file, "audio/wav")},
                data={"language_code": language_code, "model": "saaras:v4", "mode": "translit"},
            )
        return str(response.json().get("transcript", "")).strip()

    def text_to_speech(
        self, text: str, output_path: str = "./output_audio/response.wav", language_code: str = "hi-IN"
    ) -> str:
        """Synthesize speech via Bulbul TTS, or write a mock marker file in mock mode."""
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)

        if self.app_env == "mock":
            out.write_bytes(b"RIFF_MOCK_WAV")
            return str(out)

        payload = {
            "inputs": [text],
            "target_language_code": language_code,
            "speaker": "shubh",
            "model": "bulbul:v3",
        }
        response = self._post_with_backoff(SARVAM_TTS_URL, json=payload)
        audios = response.json().get("audios", [])
        if not audios:
            raise RuntimeError("Sarvam TTS returned no audio payload.")
        out.write_bytes(base64.b64decode(audios[0]))
        return str(out)
