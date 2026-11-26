import pytest
from src.voice_client import SarvamVoiceClient


def test_mock_mode_never_requires_api_key(monkeypatch, tmp_path):
    monkeypatch.setenv("APP_ENV", "mock")
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)

    client = SarvamVoiceClient()
    transcript = client.speech_to_text("./dummy.wav")
    assert "Ramesh" in transcript

    out_file = tmp_path / "out.wav"
    saved = client.text_to_speech("Ramesh ka hisab 500 rupaye hai.", str(out_file))
    assert out_file.exists()
    assert saved == str(out_file)


def test_live_mode_blocks_missing_key(monkeypatch):
    monkeypatch.setenv("APP_ENV", "live")
    monkeypatch.setenv("SARVAM_API_KEY", "your_sarvam_api_key_here")

    client = SarvamVoiceClient()
    with pytest.raises(RuntimeError, match="SARVAM_API_KEY"):
        client._headers()
