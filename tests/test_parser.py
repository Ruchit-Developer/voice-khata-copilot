from decimal import Decimal
from src.parser import normalize_hinglish_numbers, parse_utterance


def test_vernacular_number_normalization():
    assert normalize_hinglish_numbers("dedh sau rupaye") == "150 rupaye"
    assert normalize_hinglish_numbers("dhai sau aur pachas") == "250 aur 50"
    assert normalize_hinglish_numbers("sawa sau") == "125"


def test_compound_multi_intent_parsing():
    utterance = "Ramesh ne 500 diye aur Suresh ke khate mein dedh sau udhar likho"
    intents = parse_utterance(utterance)
    assert len(intents) == 2

    assert intents[0].action == "JAMA"
    assert intents[0].customer == "Ramesh"
    assert intents[0].amount == Decimal("500")

    assert intents[1].action == "UDHAR"
    assert intents[1].customer == "Suresh"
    assert intents[1].amount == Decimal("150")


def test_undo_and_balance_intents():
    intents = parse_utterance("galti ho gayi wapas lo, aur Ramesh ka hisab batao")
    assert len(intents) == 2
    assert intents[0].action == "UNDO"
    assert intents[1].action == "BALANCE"
    assert intents[1].customer == "Ramesh"


def test_romanized_and_devanagari_khata_parsing():
    roman = parse_utterance("Amit bhai ke khate mein 2000 udhar")
    assert len(roman) == 1
    assert roman[0].action == "UDHAR"
    assert roman[0].customer == "Amit Bhai"
    assert roman[0].amount == Decimal("2000")

    devanagari = parse_utterance("अमित भाई के खाते में 2000 उधार")
    assert len(devanagari) == 1
    assert devanagari[0].action == "UDHAR"
    assert devanagari[0].customer == "अमित भाई"
    assert devanagari[0].amount == Decimal("2000")


def test_compositional_hajaar_and_compound_live_asr():
    utterance = "Amitbhai ke khate mein paanch hajaar rupaye udhaar, Vikrambhai ke khate mein das hajaar rupaye jama."
    intents = parse_utterance(utterance)
    assert len(intents) == 2
    assert intents[0].action == "UDHAR"
    assert intents[0].customer == "Amitbhai"
    assert intents[0].amount == Decimal("5000")
    assert intents[1].action == "JAMA"
    assert intents[1].customer == "Vikrambhai"
    assert intents[1].amount == Decimal("10000")
