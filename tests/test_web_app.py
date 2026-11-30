from src.app import VoiceKhataController
from src.ledger import KhataLedger
from src.voice_client import SarvamVoiceClient
from src.web_app import execute_web_command, render_home_html


def test_web_ui_and_command_api(monkeypatch, tmp_path):
    monkeypatch.setenv("APP_ENV", "mock")
    controller = VoiceKhataController(KhataLedger(str(tmp_path / "web.db")), SarvamVoiceClient())

    html = render_home_html(controller.voice.app_env)
    assert "Voice Khata Copilot" in html
    assert "APP_ENV=mock" in html

    payload = execute_web_command(controller, "Amitbhai ke khate mein paanch hazaar udhar")
    assert payload["balances"][0]["name"] == "Amitbhai"
    assert payload["balances"][0]["balance"] == "5000.00"
