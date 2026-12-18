import base64
from datetime import datetime, timezone
from typing import Any
from sqlalchemy.orm import Session
from backend.app.core.dialogue import handle_dialogue_turn
from backend.app.core.profile import get_or_create_farmer
from backend.app.db.models import AuditLog, MessageLog
from backend.app.providers.tts import get_tts_provider


def process_inbound_message(
    db: Session,
    phone: str,
    channel: str = "simulator",
    text: str = "",
    lat: float | None = None,
    lon: float | None = None,
    include_audio: bool = False,
) -> dict[str, Any]:
    farmer = get_or_create_farmer(db, phone)

    now = datetime.now(timezone.utc)
    db.query(MessageLog).filter(
        MessageLog.farmer_id == farmer.id,
        MessageLog.direction == "outbound",
        MessageLog.read_at.is_(None),
    ).update({"read_at": now})

    db.add(
        MessageLog(
            farmer_id=farmer.id,
            channel=channel,
            direction="inbound",
            body=text or "[location]",
            delivery_status="received",
            read_at=now,
        )
    )
    db.commit()

    reply = handle_dialogue_turn(db, farmer, text=text, lat=lat, lon=lon)

    db.add(
        MessageLog(
            farmer_id=farmer.id,
            channel=channel,
            direction="outbound",
            body=reply["text"],
            delivery_status="sent",
        )
    )
    db.add(
        AuditLog(
            actor=channel,
            action="message_exchanged",
            entity_type="farmer",
            entity_id=str(farmer.id),
        )
    )
    db.commit()

    audio_b64 = ""
    if include_audio and reply.get("text"):
        wav_bytes = get_tts_provider().synthesize(reply["text"], lang=reply.get("language", "kn"))
        audio_b64 = base64.b64encode(wav_bytes).decode("ascii")

    return {
        "farmer_id": farmer.id,
        "phone_masked": farmer.phone_masked,
        "language": reply.get("language", farmer.language),
        "state": reply.get("state", farmer.dialogue_state),
        "text": reply["text"],
        "buttons": reply.get("buttons", []),
        "matches": reply.get("matches", []),
        "citations": reply.get("citations", []),
        "confidence": reply.get("confidence"),
        "handoff_case_id": reply.get("handoff_case_id"),
        "audio_base64": audio_b64,
    }
