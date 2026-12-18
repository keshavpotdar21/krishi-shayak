import base64
import json
from typing import Any
from sqlalchemy.orm import Session
from backend.app.config import settings
from backend.app.core.eligibility import persist_matches_for_farmer
from backend.app.core.explain import explain_match
from backend.app.core.profile import opt_out_farmer
from backend.app.db.models import AuditLog, CallSession, Farmer, SupportCase
from backend.app.providers.sms import get_sms_provider
from backend.app.providers.telephony import get_telephony_provider
from backend.app.providers.tts import get_tts_provider


def _append_turn(session: CallSession, speaker: str, text: str) -> None:
    transcript = json.loads(session.transcript_json or "[]")
    transcript.append({"speaker": speaker, "text": text})
    session.transcript_json = json.dumps(transcript, ensure_ascii=False)


def _synth_b64(text: str, lang: str) -> str:
    wav = get_tts_provider().synthesize(text, lang=lang)
    return base64.b64encode(wav).decode("ascii")


def start_call_session(db: Session, phone: str, direction: str = "inbound", lang: str = "kn") -> dict[str, Any]:
    digits = "".join(ch for ch in phone if ch.isdigit())[-10:] or phone
    farmer = db.query(Farmer).filter(Farmer.phone == digits).first()

    if direction == "outbound":
        if not farmer or farmer.status != "active" or farmer.consent_at is None:
            return {"error": "Cannot place outbound call without active farmer consent", "allowed": False}

    telephony = get_telephony_provider()
    call_id = f"call-{digits}-{direction}"
    if direction == "outbound":
        telephony.dial(digits, call_id)
    else:
        telephony.answer(call_id)

    greeting = (
        "ನಮಸ್ಕಾರ, ಇದು ಕೃಷಿ ಸಹಾಯಕ ಎಐ ಧ್ವನಿ ಸಹಾಯಕ. ಕನ್ನಡಕ್ಕೆ 1 ಒತ್ತಿರಿ, ಇಂಗ್ಲಿಷ್‌ಗೆ 2 ಒತ್ತಿರಿ."
        if lang == "kn"
        else "Hello, this is Krishi Sahayak, an AI assistant. Press 1 for Kannada, Press 2 for English."
    )
    session = CallSession(
        farmer_id=farmer.id if farmer else None,
        phone=digits,
        direction=direction,
        language=farmer.language if farmer else lang,
        state="ASK_LANG",
        transcript_json="[]",
        status="active",
    )
    _append_turn(session, "ai", greeting)
    db.add(session)
    db.add(AuditLog(actor="voice", action=f"call_started_{direction}", entity_type="call", entity_id=digits[-4:]))
    db.commit()
    db.refresh(session)

    telephony.play(call_id, b"", text=greeting)
    return {
        "session_id": session.id,
        "state": session.state,
        "language": session.language,
        "reply": greeting,
        "audio_base64": _synth_b64(greeting, session.language),
        "transcript": json.loads(session.transcript_json),
        "real_calls_enabled": settings.enable_real_calls,
    }


def step_call_session(db: Session, session_id: int, user_input: str) -> dict[str, Any]:
    session = db.query(CallSession).filter(CallSession.id == session_id).first()
    if not session:
        raise ValueError("Call session not found")

    cleaned = (user_input or "").strip()
    lower = cleaned.lower()
    _append_turn(session, "farmer", cleaned)
    telephony = get_telephony_provider()
    call_id = f"call-{session.phone}-{session.direction}"
    telephony.listen(call_id, cleaned)

    farmer = db.query(Farmer).filter(Farmer.id == session.farmer_id).first() if session.farmer_id else None

    if lower in ("stop", "ನಿಲ್ಲಿಸಿ", "9"):
        if farmer:
            opt_out_farmer(db, farmer)
        bye = "ನಿಮ್ಮನ್ನು ಕರೆ ಪಟ್ಟಿಯಿಂದ ತೆಗೆದುಹಾಕಲಾಗಿದೆ. ಧನ್ಯವಾದಗಳು." if session.language == "kn" else "You have been opted out immediately. Goodbye."
        _append_turn(session, "ai", bye)
        session.state = "ENDED"
        session.status = "completed"
        telephony.hangup(call_id)
        db.commit()
        return {
            "session_id": session.id,
            "state": session.state,
            "language": session.language,
            "reply": bye,
            "audio_base64": _synth_b64(bye, session.language),
            "transcript": json.loads(session.transcript_json),
        }

    if session.state == "ASK_LANG":
        session.language = "en" if cleaned == "2" or "english" in lower else "kn"
        get_sms_provider().send_sms(session.phone, "Krishi Sahayak Call OTP: 1234")
        session.state = "VERIFY_OTP"
        reply = (
            "ನಿಮ್ಮ ಸಂಖ್ಯೆಗೆ ಮಾದರಿ ಒಟಿಪಿ 1234 ಕಳುಹಿಸಲಾಗಿದೆ. ದೃಢೀಕರಿಸಲು 1234 ನಮೂದಿಸಿ."
            if session.language == "kn"
            else "We sent simulated SMS OTP 1234 to confirm your number. Please enter 1234."
        )
    elif session.state == "VERIFY_OTP":
        if cleaned == "1234":
            session.state = "READ_SCHEMES"
            if farmer:
                matches = persist_matches_for_farmer(db, farmer)
                top = [m for m in matches if m["status"] in ("eligible", "maybe", "near_miss")][:2]
                if top:
                    lines = [
                        f"{m['name_kn'] if session.language == 'kn' else m['name_en']} ({m['status']})"
                        for m in top
                    ]
                    scheme_text = "; ".join(lines)
                else:
                    scheme_text = "PM-KISAN"
            else:
                scheme_text = "No profile found; visit Raitha Samparka Kendra"
            reply = (
                f"ನಿಮ್ಮ ಪ್ರಮುಖ ಯೋಜನೆಗಳು: {scheme_text}. ವಿವರಗಳಿಗೆ 1 ಒತ್ತಿರಿ, ಅಧಿಕಾರಿಯೊಂದಿಗೆ ಮಾತನಾಡಲು 2 ಒತ್ತಿರಿ."
                if session.language == "kn"
                else f"Your top matched schemes: {scheme_text}. Press 1 for details, 2 to talk to an officer."
            )
        else:
            reply = "ದಯವಿಟ್ಟು 1234 ನಮೂದಿಸಿ." if session.language == "kn" else "Please enter simulated OTP 1234."
    elif session.state == "READ_SCHEMES":
        if cleaned == "1":
            if farmer:
                matches = persist_matches_for_farmer(db, farmer)
                first = matches[0] if matches else None
                detail = explain_match(first, lang=session.language) if first else "Confirm at Raitha Samparka Kendra."
            else:
                detail = "Register in chat to view matched scheme checklist."
            reply = (
                f"{detail} ಅಧಿಕಾರಿಗೆ 2 ಒತ್ತಿರಿ ಅಥವಾ ಕರೆ ಮುಗಿಸಲು 3 ಒತ್ತಿರಿ."
                if session.language == "kn"
                else f"{detail} Press 2 for an officer or 3 to end call."
            )
        elif cleaned == "2":
            if farmer:
                db.add(
                    SupportCase(
                        farmer_id=farmer.id,
                        transcript_json=session.transcript_json,
                        status="open",
                    )
                )
            session.state = "ENDED"
            session.status = "handed_off"
            telephony.hangup(call_id)
            reply = (
                "ನಿಮ್ಮ ಕರೆಯನ್ನು ಕೃಷಿ ಅಧಿಕಾರಿಗೆ ವರ್ಗಾಯಿಸಲಾಗಿದೆ. ಧನ್ಯವಾದಗಳು."
                if session.language == "kn"
                else "Your request has been handed off to an agriculture officer. Goodbye."
            )
        else:
            session.state = "ENDED"
            session.status = "completed"
            telephony.hangup(call_id)
            reply = "ಕರೆ ಮಾಡಿದ್ದಕ್ಕಾಗಿ ಧನ್ಯವಾದಗಳು." if session.language == "kn" else "Thank you for calling Krishi Sahayak. Goodbye."
    else:
        session.state = "ENDED"
        session.status = "completed"
        reply = "ಧನ್ಯವಾದಗಳು." if session.language == "kn" else "Goodbye."

    _append_turn(session, "ai", reply)
    db.commit()
    telephony.play(call_id, b"", text=reply)
    return {
        "session_id": session.id,
        "state": session.state,
        "language": session.language,
        "reply": reply,
        "audio_base64": _synth_b64(reply, session.language),
        "transcript": json.loads(session.transcript_json),
    }
