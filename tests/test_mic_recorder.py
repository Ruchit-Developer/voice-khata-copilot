from src.mic_recorder import render_wave_bar


def test_render_wave_bar_idle_vs_voice_detected():
    idle = render_wave_bar(0.001, threshold=0.015)
    assert "LISTENING" in idle
    assert "(...)" in idle

    active = render_wave_bar(0.06, threshold=0.015)
    assert "VOICE DETECTED" in active
    assert "(OK)" in active
