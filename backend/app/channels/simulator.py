from typing import Any
from sqlalchemy.orm import Session
from backend.app.core.gateway import process_inbound_message


def handle_simulator_message(db: Session, payload: dict[str, Any]) -> dict[str, Any]:
    return process_inbound_message(
        db=db,
        phone=str(payload.get("phone", "9999999999")),
        channel="simulator",
        text=str(payload.get("text", "")),
        lat=payload.get("lat"),
        lon=payload.get("lon"),
        include_audio=bool(payload.get("include_audio", False)),
    )
