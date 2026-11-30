# Voice Khata Copilot — Small Business Track (India Runs on Voice)

A voice-first, Hinglish/Indic bookkeeping and *khata* assistant built with **Antigravity CLI**, **Wispr Flow**, and **Sarvam AI** (`saaras:v4` ASR + `bulbul:v3` TTS).

## System Architecture

```
Microphone (16kHz Mono + Live Wave VAD)
   │
   ▼
Sarvam Saaras v4 ASR (mode="translit", auto language detection)
   │
   ▼
Compositional Hinglish Parser (./src/parser.py)
   ├── Vernacular multipliers (paanch hajaar -> 5000, dedh sau -> 150)
   ├── Compound multi-intent splitting (UDHAR + JAMA + BALANCE + UNDO + SUMMARY)
   │
   ▼
ACID SQLite Ledger (./src/ledger.py)
   ├── Exact integer paise / Decimal arithmetic (zero float drift)
   ├── Customer disambiguation guard (blocks ambiguous writes)
   ├── Voice-first soft-undo & daily hisab summary
   │
   ▼
Sarvam Bulbul v3 TTS + Hands-Free WAV Playback
```

## Key Engineering Differentiators
* **Zero Hallucinated Math:** Financial totals are computed in SQLite using integer paise and Python `Decimal`.
* **Disambiguation Guard:** Ambiguous names (e.g., *"Ramesh"* when multiple exist) halt writes and prompt for clarification.
* **Compound Utterance Execution:** Handles multiple customers and mixed `UDHAR`/`JAMA` intents in a single spoken sentence.
* **Mock-First Credit Protection:** Defaults to `APP_ENV=mock` so offline tests and demos never burn live API credits unintentionally.

## Quickstart (Isolated Virtual Environment)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Run Offline Verification Suite
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

### Run Interactive Voice Khata CLI
Set `APP_ENV=live` and `SARVAM_API_KEY` in `./.env` for real audio transcription and speech playback:
```powershell
.\.venv\Scripts\python.exe -m src.app
```

### One-Command Docker Start (Zero Secret Keys Required)
```bash
docker build -t voice-khata-copilot . && docker run -it --rm voice-khata-copilot
```
