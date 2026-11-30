import re
from dataclasses import dataclass
from decimal import Decimal

NUMBER_WORDS: dict[str, int] = {
    "ek": 1, "do": 2, "teen": 3, "char": 4, "paanch": 5, "panch": 5,
    "chhe": 6, "che": 6, "saat": 7, "sat": 7, "aath": 8, "ath": 8,
    "nau": 9, "das": 10, "gyarah": 11, "barah": 12, "pandrah": 15,
    "bees": 20, "pachis": 25, "pachees": 25, "tees": 30, "chalis": 40,
    "pachas": 50, "saath": 60, "sattar": 70, "assi": 80, "nabbe": 90,
}

VERNACULAR_PHRASES: dict[str, str] = {
    "sawa sau": "125",
    "sawa so": "125",
    "dedh sau": "150",
    "dedh so": "150",
    "dhai sau": "250",
    "dhai so": "250",
    "dedh hazaar": "1500",
    "dedh hajaar": "1500",
    "dhai hazaar": "2500",
    "dhai hajaar": "2500",
}

UNDO_KEYWORDS = ("galti", "undo", "wapas", "cancel", "hatao", "गलती", "वापस", "हटाओ")
SUMMARY_KEYWORDS = (
    "sabka hisab", "sab ka hisab", "sabhi hisab", "sabhi ka hisab", "sabhi grahak",
    "all balance", "kul hisab", "total hisab", "daily summary", "sabka balance", "सबका हिसाब",
)
BALANCE_KEYWORDS = ("hisab", "balance", "kitna", "baki hai", "batao", "हिसाब", "बकाया", "बताओ")
JAMA_KEYWORDS = ("jama", "diye", "diya", "mile", "mila", "paid", "received", "जमा", "दिए", "दिया", "मिले", "मिला")
UDHAR_KEYWORDS = ("udhar", "udhaar", "likho", "likh", "khate", "khata", "credit", "उधार", "उधर", "लिखो", "खाते", "खत")


@dataclass(frozen=True)
class ParsedIntent:
    action: str  # UDHAR, JAMA, BALANCE, UNDO
    customer: str | None
    amount: Decimal | None
    raw_clause: str


def normalize_hinglish_numbers(text: str) -> str:
    """Replace spoken Hinglish number phrases and multipliers with ASCII digits."""
    normalized = text.lower()
    for phrase, digits in sorted(VERNACULAR_PHRASES.items(), key=lambda x: -len(x[0])):
        normalized = re.sub(rf"\b{re.escape(phrase)}\b", digits, normalized)

    words_pattern = "|".join(sorted(NUMBER_WORDS.keys(), key=len, reverse=True))
    normalized = re.sub(
        rf"\b({words_pattern})\s+(?:hazaar|hajar|hajaar)\b",
        lambda m: str(NUMBER_WORDS[m.group(1)] * 1000),
        normalized,
    )
    normalized = re.sub(
        rf"\b({words_pattern})\s+(?:sau|so)\b",
        lambda m: str(NUMBER_WORDS[m.group(1)] * 100),
        normalized,
    )
    for word, val in NUMBER_WORDS.items():
        normalized = re.sub(rf"\b{word}\b", str(val), normalized)
    normalized = re.sub(r"\b(?:hazaar|hajar|hajaar)\b", "1000", normalized)
    normalized = re.sub(r"\b(?:sau|so)\b", "100", normalized)
    return normalized


def _extract_customer(clause: str) -> str | None:
    match = re.search(
        r"([^\s\d]+(?:\s+[^\s\d]+)?)\s+(?:ko|ke|ne|ka|ki|को|के|क|ने|का|की)\b",
        clause,
    )
    if match:
        return " ".join(w.capitalize() for w in match.group(1).split())
    return None


def _extract_amount(clause: str) -> Decimal | None:
    match = re.search(r"\b(\d+(?:\.\d{1,2})?)\b", clause)
    if match:
        return Decimal(match.group(1))
    return None


def parse_utterance(utterance: str) -> list[ParsedIntent]:
    """Split a compound Hinglish utterance into deterministic structured intents."""
    normalized = normalize_hinglish_numbers(utterance)
    clauses = [c.strip() for c in re.split(r"\b(?:aur|and|phir)\b|,", normalized) if c.strip()]
    intents: list[ParsedIntent] = []

    for clause in clauses:
        if any(kw in clause for kw in UNDO_KEYWORDS):
            intents.append(ParsedIntent("UNDO", _extract_customer(clause), None, clause))
        elif any(kw in clause for kw in SUMMARY_KEYWORDS):
            intents.append(ParsedIntent("SUMMARY", None, None, clause))
        elif any(kw in clause for kw in BALANCE_KEYWORDS):
            intents.append(ParsedIntent("BALANCE", _extract_customer(clause), None, clause))
        elif any(kw in clause for kw in JAMA_KEYWORDS):
            intents.append(ParsedIntent("JAMA", _extract_customer(clause), _extract_amount(clause), clause))
        elif any(kw in clause for kw in UDHAR_KEYWORDS):
            intents.append(ParsedIntent("UDHAR", _extract_customer(clause), _extract_amount(clause), clause))

    return intents
