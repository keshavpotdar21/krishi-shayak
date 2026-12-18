import base64
from typing import Any, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session
from backend.app.channels.simulator import handle_simulator_message
from backend.app.channels.voice import start_call_session, step_call_session
from backend.app.channels.whatsapp import handle_whatsapp_webhook
from backend.app.core.dialogue import normalize_crops, normalize_irrigation, normalize_taluk
from backend.app.core.eligibility import persist_matches_for_farmer
from backend.app.core.explain import explain_match
from backend.app.core.extras import (
    find_nearest_outlets,
    get_harvest_plan,
    get_market_prices,
    get_weather_alert,
    upsert_application_status,
)
from backend.app.core.gateway import process_inbound_message
from backend.app.core.i18n import t
from backend.app.core.profile import get_or_create_farmer, profile_to_dict, record_consent, upsert_profile_fields
from backend.app.core.trainer import get_trainer
from backend.app.db.database import get_db
from backend.app.db.models import ApplicationRecord, Farmer
from backend.app.providers.stt import get_stt_provider
from backend.app.providers.tts import get_tts_provider

router = APIRouter(prefix="/api", tags=["channel"])


class ChannelMessageIn(BaseModel):
    phone: str = "9999999999"
    channel: str = "simulator"
    text: str = ""
    lat: Optional[float] = None
    lon: Optional[float] = None
    include_audio: bool = False


class CallStartIn(BaseModel):
    phone: str
    lang: str = "kn"


class CallTurnIn(BaseModel):
    input: str


class ProfileUpdateIn(BaseModel):
    fields: dict[str, Any]
    source: str = "self_declared"
    trust_level: int = 1


class ApplicationStatusIn(BaseModel):
    status: str


class TrainSampleIn(BaseModel):
    question: str
    answer: str
    lang: str = "kn"
    intent: str = "custom_qa"
    doc_id: str = "doc-custom"


class TTSRequestIn(BaseModel):
    text: str
    lang: str = "kn"


class FarmerRegisterIn(BaseModel):
    phone: str
    language: str = "kn"
    name: str
    taluk: str = "Mandya"
    village: str = "Kiragavalu"
    land_acres: float = 2.0
    crops: list[str] = ["paddy"]
    irrigation: str = "rainfed"
    has_bank_account: bool = True
    has_enterprise: bool = False
    age: int = 38
    consent: bool = True


class FarmerLoginIn(BaseModel):
    phone: str
    language: Optional[str] = None


@router.post("/farmers/register")
def register_farmer(payload: FarmerRegisterIn, db: Session = Depends(get_db)):
    if not payload.consent:
        raise HTTPException(status_code=400, detail="Consent is required before saving farmer profile")
    farmer = get_or_create_farmer(db, payload.phone)
    lang = "kn" if payload.language == "kn" else "en"
    farmer.language = lang
    farmer.dialogue_state = "MENU"
    farmer.dialogue_context_json = "{}"
    record_consent(db, farmer, granted=True)
    taluk_norm = normalize_taluk(payload.taluk)
    crops_norm = normalize_crops(payload.crops)
    irr_norm = normalize_irrigation(payload.irrigation)
    upsert_profile_fields(
        db,
        farmer,
        {
            "name": payload.name.strip() or "Farmer",
            "taluk": taluk_norm,
            "district": taluk_norm,
            "village": payload.village.strip() or taluk_norm,
            "hobli": payload.village.strip() or taluk_norm,
            "land_acres": float(payload.land_acres),
            "crops": crops_norm,
            "irrigation": irr_norm,
            "has_bank_account": bool(payload.has_bank_account),
            "has_enterprise": bool(payload.has_enterprise),
            "age": int(payload.age),
            "is_govt_employee": False,
        },
        source="self_declared",
        trust_level=1,
    )
    matches = persist_matches_for_farmer(db, farmer)
    explained = [
        {**m, "explanation": explain_match(m, lang=lang)}
        for m in matches
    ]
    welcome_msg = (
        f"ನಮಸ್ಕಾರ {farmer.name}! ನಿಮ್ಮ ಪ್ರೊಫೈಲ್ ಉಳಿಸಲಾಗಿದೆ. ನಿಮ್ಮ {len(explained)} ಯೋಜನೆಗಳ ಅರ್ಹತೆ ಸಿದ್ಧವಾಗಿದೆ."
        if lang == "kn"
        else f"Welcome {farmer.name}! Your profile is saved and {len(explained)} schemes were matched."
    )
    wav_bytes = get_tts_provider().synthesize(welcome_msg, lang=lang)
    return {
        "farmer_id": farmer.id,
        "phone_masked": farmer.phone_masked,
        "language": lang,
        "state": "MENU",
        "text": welcome_msg,
        "buttons": t("menu_buttons", lang),
        "matches": explained,
        "profile": profile_to_dict(farmer),
        "audio_base64": base64.b64encode(wav_bytes).decode("ascii"),
    }


@router.post("/farmers/login")
def login_farmer(payload: FarmerLoginIn, db: Session = Depends(get_db)):
    digits = "".join(ch for ch in payload.phone if ch.isdigit())[-10:] or payload.phone
    farmer = db.query(Farmer).filter(Farmer.phone == digits).first()
    if not farmer or not farmer.profile:
        raise HTTPException(status_code=404, detail="Farmer not registered yet. Please enter your details.")
    if payload.language in ("kn", "en"):
        farmer.language = payload.language
    farmer.dialogue_state = "MENU"
    db.commit()
    lang = farmer.language or "kn"
    matches = persist_matches_for_farmer(db, farmer)
    explained = [
        {**m, "explanation": explain_match(m, lang=lang)}
        for m in matches
    ]
    welcome_msg = (
        f"ನಮಸ್ಕಾರ {farmer.name}! ನಿಮ್ಮ ಖಾತೆಗೆ ಲಾಗಿನ್ ಆಗಿದ್ದೀರಿ."
        if lang == "kn"
        else f"Welcome back {farmer.name}! You are logged in."
    )
    wav_bytes = get_tts_provider().synthesize(welcome_msg, lang=lang)
    return {
        "farmer_id": farmer.id,
        "phone_masked": farmer.phone_masked,
        "language": lang,
        "state": "MENU",
        "text": welcome_msg,
        "buttons": t("menu_buttons", lang),
        "matches": explained,
        "profile": profile_to_dict(farmer),
        "audio_base64": base64.b64encode(wav_bytes).decode("ascii"),
    }


@router.post("/channel/message")
def channel_message(payload: ChannelMessageIn, db: Session = Depends(get_db)):
    if payload.channel == "simulator":
        return handle_simulator_message(db, payload.model_dump())
    return process_inbound_message(
        db=db,
        phone=payload.phone,
        channel=payload.channel,
        text=payload.text,
        lat=payload.lat,
        lon=payload.lon,
        include_audio=payload.include_audio,
    )


@router.post("/channel/audio")
async def channel_audio(
    phone: str = Form("9999999999"),
    lang_hint: Optional[str] = Form(None),
    transcript_hint: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
):
    raw_bytes = b""
    filename = ""
    if file is not None:
        raw_bytes = await file.read()
        filename = file.filename or ""
    if transcript_hint and not raw_bytes:
        raw_bytes = f"TEXT:{transcript_hint}".encode("utf-8")
    elif transcript_hint and len(raw_bytes) > 0 and not any(k in filename.lower() for k in ("kn_", "en_")):
        raw_bytes = f"TEXT:{transcript_hint}".encode("utf-8")

    stt = get_stt_provider()
    transcript = stt.transcribe(raw_bytes, lang_hint=lang_hint, filename=filename)
    result = process_inbound_message(
        db=db,
        phone=phone,
        channel="simulator",
        text=transcript.text,
        include_audio=True,
    )
    result["transcript"] = {
        "text": transcript.text,
        "language": transcript.language,
        "confidence": transcript.confidence,
    }
    return result


@router.post("/channel/tts")
def channel_tts(payload: TTSRequestIn):
    wav = get_tts_provider().synthesize(payload.text, lang=payload.lang)
    return {"audio_base64": base64.b64encode(wav).decode("ascii"), "mime": "audio/wav"}


@router.post("/webhook/whatsapp")
def whatsapp_webhook(payload: dict[str, Any], db: Session = Depends(get_db)):
    return handle_whatsapp_webhook(db, payload)


@router.post("/call/inbound")
def call_inbound(payload: CallStartIn, db: Session = Depends(get_db)):
    return start_call_session(db, phone=payload.phone, direction="inbound", lang=payload.lang)


@router.post("/call/outbound")
def call_outbound(payload: CallStartIn, db: Session = Depends(get_db)):
    res = start_call_session(db, phone=payload.phone, direction="outbound", lang=payload.lang)
    if res.get("error"):
        raise HTTPException(status_code=400, detail=res["error"])
    return res


@router.post("/call/{session_id}/turn")
def call_turn(session_id: int, payload: CallTurnIn, db: Session = Depends(get_db)):
    try:
        return step_call_session(db, session_id=session_id, user_input=payload.input)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/farmers/by-phone/{phone}")
def farmer_by_phone(phone: str, db: Session = Depends(get_db)):
    digits = "".join(ch for ch in phone if ch.isdigit())[-10:] or phone
    farmer = db.query(Farmer).filter(Farmer.phone == digits).first()
    if not farmer:
        raise HTTPException(status_code=404, detail="Farmer not found")
    matches = persist_matches_for_farmer(db, farmer)
    apps = {
        a.scheme_id: a.status
        for a in db.query(ApplicationRecord).filter(ApplicationRecord.farmer_id == farmer.id).all()
    }
    return {
        "farmer": {
            "id": farmer.id,
            "phone_masked": farmer.phone_masked,
            "language": farmer.language,
            "status": farmer.status,
            "dialogue_state": farmer.dialogue_state,
            "consent_at": farmer.consent_at.isoformat() if farmer.consent_at else None,
        },
        "profile": profile_to_dict(farmer),
        "matches": [
            {**m, "explanation": explain_match(m, lang=farmer.language), "application_status": apps.get(m["scheme_id"], "not_started")}
            for m in matches
        ],
    }


@router.get("/farmers/{farmer_id}/matches")
def farmer_matches(farmer_id: int, db: Session = Depends(get_db)):
    farmer = db.query(Farmer).filter(Farmer.id == farmer_id).first()
    if not farmer:
        raise HTTPException(status_code=404, detail="Farmer not found")
    matches = persist_matches_for_farmer(db, farmer)
    apps = {
        a.scheme_id: a.status
        for a in db.query(ApplicationRecord).filter(ApplicationRecord.farmer_id == farmer.id).all()
    }
    return {
        "farmer_id": farmer.id,
        "profile": profile_to_dict(farmer),
        "matches": [
            {**m, "explanation": explain_match(m, lang=farmer.language), "application_status": apps.get(m["scheme_id"], "not_started")}
            for m in matches
        ],
    }


@router.post("/farmers/{farmer_id}/profile")
def update_farmer_profile(farmer_id: int, payload: ProfileUpdateIn, db: Session = Depends(get_db)):
    farmer = db.query(Farmer).filter(Farmer.id == farmer_id).first()
    if not farmer:
        raise HTTPException(status_code=404, detail="Farmer not found")
    upsert_profile_fields(db, farmer, payload.fields, source=payload.source, trust_level=payload.trust_level)
    matches = persist_matches_for_farmer(db, farmer)
    return {"profile": profile_to_dict(farmer), "matches": matches}


@router.post("/farmers/{farmer_id}/applications/{scheme_id}")
def update_application(farmer_id: int, scheme_id: str, payload: ApplicationStatusIn, db: Session = Depends(get_db)):
    rec = upsert_application_status(db, farmer_id=farmer_id, scheme_id=scheme_id, status=payload.status)
    return {"farmer_id": rec.farmer_id, "scheme_id": rec.scheme_id, "status": rec.status}


@router.get("/extras/weather")
def weather_endpoint(taluk: str = "Mandya", lang: str = "kn"):
    return get_weather_alert(taluk=taluk, lang=lang)


@router.get("/extras/prices")
def prices_endpoint(crop: str = "", market: str = "", lang: str = "kn"):
    return {"prices": get_market_prices(crop=crop, market=market, lang=lang)}


@router.get("/extras/harvest")
def harvest_endpoint(crop: str = "paddy", sowing_date: str = "", lang: str = "kn"):
    return get_harvest_plan(crop=crop, sowing_date_str=sowing_date, lang=lang)


@router.get("/extras/outlets")
def outlets_endpoint(taluk: str = "Mandya", lat: Optional[float] = None, lon: Optional[float] = None):
    return {"outlets": find_nearest_outlets(taluk=taluk, lat=lat, lon=lon)}


@router.get("/llm/status")
def llm_status():
    trainer = get_trainer()
    return {
        "samples": len(trainer.records),
        "trained_accuracy": trainer.trained_accuracy,
        "vocab_size": len(trainer.idf),
        "intents": sorted(list(trainer.intent_priors.keys())),
        "records": trainer.records,
    }


@router.post("/llm/train")
def llm_train(payload: Optional[TrainSampleIn] = None):
    trainer = get_trainer()
    if payload is not None:
        metrics = trainer.add_sample_and_retrain(
            question=payload.question,
            answer=payload.answer,
            lang=payload.lang,
            intent=payload.intent,
            doc_id=payload.doc_id,
        )
    else:
        metrics = trainer.train()
    return {"status": "trained", "metrics": metrics}
