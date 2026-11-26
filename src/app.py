import os
from src.ledger import KhataLedger
from src.mic_recorder import play_wav, record_with_wave_meter
from src.parser import ParsedIntent, parse_utterance
from src.voice_client import SarvamVoiceClient


class VoiceKhataController:
    """Orchestrates ASR -> Intent Parsing -> Disambiguation -> ACID Ledger -> TTS."""

    def __init__(self, ledger: KhataLedger, voice: SarvamVoiceClient) -> None:
        self.ledger = ledger
        self.voice = voice

    def _resolve_customer(self, name: str | None, create_if_missing: bool) -> tuple[dict | None, str | None]:
        if not name:
            return None, "Grahak ka naam samajh nahi aaya. Kripya dobara bolein."
        matches = self.ledger.find_customers(name)
        if len(matches) > 1:
            options = ", ".join(m["name"] for m in matches)
            return None, f"Ek se zyada grahak mile ({options}). Kripya poora naam batayein."
        if len(matches) == 1:
            return matches[0], None
        if create_if_missing:
            cid = self.ledger.add_customer(name)
            return {"id": cid, "name": name}, None
        return None, f"'{name}' naam ka koi grahak nahi mila."

    def _execute_intent(self, intent: ParsedIntent) -> str:
        if intent.action == "UNDO":
            reverted = self.ledger.undo_last_transaction()
            if not reverted:
                return "Wapas lene ke liye koi pichli entry nahi mili."
            return f"Pichli {reverted['tx_type']} entry ({reverted['amount_rupees']} rupaye) wapas le li gayi."

        if intent.action == "SUMMARY":
            balances = self.ledger.get_all_balances()
            if not balances:
                return "Khata abhi khali hai. Koi grahak darj nahi hai."
            summary_parts = [f"{b['name']}: {b['balance']} rupaye" for b in balances]
            return "Sabka kul hisab: " + ", ".join(summary_parts) + "."

        create_missing = intent.action in ("UDHAR", "JAMA")
        customer, error = self._resolve_customer(intent.customer, create_if_missing=create_missing)
        if error or not customer:
            return error or "Grahak resolve nahi ho saka."

        if intent.action == "BALANCE":
            bal = self.ledger.get_balance(customer["id"])
            return f"{customer['name']} ka kul baki hisab {bal} rupaye hai."

        if intent.amount is None or intent.amount <= 0:
            return f"{customer['name']} ke liye sahi rakam nahi mili."

        self.ledger.record_transaction(customer["id"], intent.action, intent.amount, intent.raw_clause)
        new_bal = self.ledger.get_balance(customer["id"])
        return f"{customer['name']} ke khate mein {intent.amount} rupaye {intent.action} darj. Naya baki: {new_bal} rupaye."

    def handle_transcript(self, transcript: str) -> list[str]:
        intents = parse_utterance(transcript)
        if not intents:
            return ["Koi khata command samajh nahi aaya. Udhar, jama, hisab ya undo bolein."]
        return [self._execute_intent(intent) for intent in intents]

    def process_audio(self, audio_path: str = "./sample.wav") -> dict:
        transcript = self.voice.speech_to_text(audio_path)
        responses = self.handle_transcript(transcript)
        summary = " ".join(responses)
        audio_out = self.voice.text_to_speech(summary)
        return {"transcript": transcript, "responses": responses, "audio_out": audio_out}


def main() -> None:
    db_path = os.getenv("DB_PATH", "./khata_ledger.db")
    controller = VoiceKhataController(KhataLedger(db_path), SarvamVoiceClient())
    print(f"Voice Khata Ready (APP_ENV={controller.voice.app_env}).")
    print("Commands: 'mic' = live mic + wave detector | Enter = mock audio | or dictate via Wispr Flow | 'exit' = quit")
    while True:
        user_input = input("\nSpeak/Dictate: ").strip()
        if user_input.lower() == "exit":
            break
        if user_input.lower() == "mic":
            try:
                audio_file = record_with_wave_meter()
                result = controller.process_audio(audio_file)
                print(f"[ASR]: {result['transcript']}")
                for line in result["responses"]:
                    print(f"[KHATA]: {line}")
                print(f"[TTS]: Saved -> {result['audio_out']}")
                if play_wav(result["audio_out"]):
                    print("[AUDIO]: Playback complete.")
            except Exception as exc:
                print(f"[ERROR]: {exc}")
        elif not user_input:
            result = controller.process_audio()
            print(f"[ASR]: {result['transcript']}")
            for line in result["responses"]:
                print(f"[KHATA]: {line}")
            print(f"[TTS]: Saved -> {result['audio_out']}")
        else:
            for line in controller.handle_transcript(user_input):
                print(f"[KHATA]: {line}")


if __name__ == "__main__":
    main()
