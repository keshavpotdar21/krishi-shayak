from typing import Any
from sqlalchemy.orm import Session
from backend.app.config import settings
from backend.app.core.gateway import process_inbound_message


def handle_whatsapp_webhook(db: Session, payload: dict[str, Any]) -> dict[str, Any]:
    if not settings.enable_whatsapp_webhook:
        return {"status": "disabled", "message": "WhatsApp webhook flag is off"}
    entry = payload.get("entry", [{}])[0]
    changes = entry.get("changes", [{}])[0]
    value = changes.get("value", {})
    messages = value.get("messages", [])
    if not messages:
        return {"status": "ignored"}
    msg = messages[0]
    phone = msg.get("from", "")
    text = msg.get("text", {}).get("body", "")
    return process_inbound_message(db=db, phone=phone, channel="whatsapp", text=text)
