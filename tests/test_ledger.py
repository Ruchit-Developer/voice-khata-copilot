from decimal import Decimal
import pytest
from src.ledger import KhataLedger, to_paise, from_paise


def test_paise_conversion_avoids_float_drift():
    assert to_paise("150.50") == 15050
    assert to_paise(0.1 + 0.2) == 30
    assert from_paise(15050) == Decimal("150.50")


def test_disambiguation_returns_multiple_matches(tmp_path):
    ledger = KhataLedger(str(tmp_path / "test.db"))
    ledger.add_customer("Ramesh Sharma")
    ledger.add_customer("Ramesh Patel")
    matches = ledger.find_customers("Ramesh")
    assert len(matches) == 2
    assert [m["name"] for m in matches] == ["Ramesh Patel", "Ramesh Sharma"]


def test_udhar_jama_and_voice_undo(tmp_path):
    ledger = KhataLedger(str(tmp_path / "test.db"))
    cid = ledger.add_customer("Suresh Kirana")

    ledger.record_transaction(cid, "UDHAR", "500.00", "2kg sugar")
    ledger.record_transaction(cid, "JAMA", "150.50", "cash received")
    assert ledger.get_balance(cid) == Decimal("349.50")

    reverted = ledger.undo_last_transaction(cid)
    assert reverted is not None
    assert reverted["amount_rupees"] == Decimal("150.50")
    assert ledger.get_balance(cid) == Decimal("500.00")


def test_invalid_transaction_raises(tmp_path):
    ledger = KhataLedger(str(tmp_path / "test.db"))
    cid = ledger.add_customer("Meena")
    with pytest.raises(ValueError):
        ledger.record_transaction(cid, "INVALID", "100")
    with pytest.raises(ValueError):
        ledger.record_transaction(cid, "UDHAR", "-50")
