from decimal import Decimal
from src.app import VoiceKhataController
from src.ledger import KhataLedger
from src.voice_client import SarvamVoiceClient


def test_end_to_end_disambiguation_and_compound_flow(monkeypatch, tmp_path):
    monkeypatch.setenv("APP_ENV", "mock")
    ledger = KhataLedger(str(tmp_path / "e2e.db"))
    ledger.add_customer("Ramesh Sharma")
    ledger.add_customer("Ramesh Patel")

    controller = VoiceKhataController(ledger, SarvamVoiceClient())

    # Ambiguous Ramesh should trigger disambiguation, not write to DB
    ambiguous = controller.handle_transcript("Ramesh ke khate mein 200 udhar likho")
    assert len(ambiguous) == 1
    assert "Ek se zyada grahak mile" in ambiguous[0]

    # Unambiguous compound utterance + undo
    res = controller.handle_transcript("Suresh ke khate mein dedh sau udhar likho aur Suresh ne 50 diye")
    assert len(res) == 2
    suresh = ledger.find_customers("Suresh")[0]
    assert ledger.get_balance(suresh["id"]) == Decimal("100.00")

    undo_res = controller.handle_transcript("galti ho gayi wapas lo")
    assert "wapas le li gayi" in undo_res[0]
    assert ledger.get_balance(suresh["id"]) == Decimal("150.00")

    summary_res = controller.handle_transcript("sabka hisab batao")
    assert "Sabka kul hisab:" in summary_res[0]
    assert "Suresh: 150.00 rupaye" in summary_res[0]

    sabhi_res = controller.handle_transcript("Sabhi grahak ke hisab batao.")
    assert "Sabka kul hisab:" in sabhi_res[0]
