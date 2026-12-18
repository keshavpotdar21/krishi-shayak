# Krishi Sahayak (ಕೃಷಿ ಸಹಾಯಕ)

A WhatsApp-first, voice-enabled AI assistant for Karnataka farmers in **Kannada and English**, built with a deterministic YAML scheme eligibility engine, bilingual Q&A training & retrieval, simulated toll-free AI voice calls, officer approvals, 9:16 scheme video generation, and multi-channel notification fallback.

## Key Capabilities

1. **Deterministic Eligibility Engine (`data/schemes/*.yaml`)**
   - Models PM-KISAN, PMFBY, Kisan Credit Card (KCC), PMFME, and Karnataka Krishi Bhagya with `verify: true` illustrative flags.
   - Outputs `eligible`, `maybe` (self-declared trust level 1), `near_miss` ("one step away" single action), and `not_eligible`, plus document checklists, apply steps, and co-occurring scheme bundles.
2. **Bilingual LLM Training & RAG (`backend/app/core/trainer.py`, `backend/app/core/rag.py`, `data/training/qa_pairs.jsonl`)**
   - Trains a bilingual Kannada & English TF-IDF + character n-gram Q&A intent & retrieval model directly on `data/training/qa_pairs.jsonl`.
   - Officers can add new Kannada/English Q&A pairs and retrain live from the Officer Dashboard (`LLM Training & Audit` tab) or via `POST /api/llm/train`.
   - Supports optional hosted LLM via `LLM_PROVIDER=hosted` and `LLM_API_KEY` in `.env`, while defaulting to `mock` for 100% offline demos.
   - Enforces retrieval confidence threshold (`RETRIEVAL_CONFIDENCE_MIN`) with automatic officer inbox handoff and refuses to invent unverified monetary amounts or request Aadhaar/bank numbers/application OTPs.
3. **Voice-Enabled Features in Kannada (`kn-IN`) & English (`en-IN`)**
   - Chat voice notes (`POST /api/channel/audio`) and TTS WAV synthesis (`POST /api/channel/tts`).
   - Browser Web Speech API (`SpeechRecognition` & `speechSynthesis`) integrated into the React UI for real-time microphone dictation and spoken audio replies, with offline WAV audio fallback via `MockSpeechProvider`.
   - Simulated Toll-Free AI Voice Call (`POST /api/call/inbound`, `POST /api/call/outbound`) with DTMF keypad, SMS OTP confirmation (`1234`), and scheme readout.
4. **Officer Dashboard & Video Generator**
   - **Coverage View**: Taluk/hobli/village metrics (`registered`, `eligible_uninformed`, `informed`, `applications_started`).
   - **Approvals & 9:16 Video**: Officer script approval workflow + Pillow/PyAV vertical 480p MP4 generator (`< 16 MB`) with TTS audio and subtitles.
   - **Proactive Broadcast & Fallback Chain**: `whatsapp` -> `sms` -> `ai_call` -> `officer_task`, honoring consent, opt-out (`STOP` / `ನಿಲ್ಲಿಸಿ`), quiet hours, and weekly message caps.

## Local Setup & Run

### 1. Backend
```powershell
py -3.13 -m pip install fastapi uvicorn pydantic pydantic-settings sqlalchemy pyyaml pillow av numpy requests python-multipart apscheduler pytest httpx
py -3.13 scripts/seed.py
py -3.13 -m uvicorn backend.app.main:app --reload --port 8000
```

### 2. Frontend
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

### 3. Tests & End-to-End Demo Script
```powershell
py -3.13 -m pytest backend/app/tests -v
py -3.13 scripts/demo_run.py
```

## Officer Login (MVP)
- Username: `officer`
- Password: `change-me` (configured in `.env`)

## Compliance & Privacy Notes (MVP Documentation)
- **India DPDP Act 2023**: Explicit consent recorded with timestamp and scope (`consent_logs`) before storing profiles or sending proactive alerts. Supports instant opt-out (`STOP` / `ನಿಲ್ಲಿಸಿ`) and `delete my data`.
- **WhatsApp Business Policy**: Requires opt-in before outbound template alerts; real webhook adapter is behind `ENABLE_WHATSAPP_WEBHOOK=false`.
- **TRAI DND & Calling Rules**: Outbound AI calls require active consent and are gated by `ENABLE_REAL_CALLS=false`, calling window, and immediate stop on request.
- **Data Safety**: Uses synthetic farmer data only; phone numbers are masked outside the database (`XXXXXX0001`). Never requests Aadhaar, bank account numbers, or application OTPs.
