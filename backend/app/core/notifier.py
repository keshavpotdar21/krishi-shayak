import json
from datetime import datetime, timedelta, timezone
from typing import Any
from sqlalchemy.orm import Session
from backend.app.config import settings
from backend.app.core.eligibility import load_scheme_yamls
from backend.app.db.models import (
    AuditLog,
    Farmer,
    MatchRecord,
    MessageLog,
    NotificationJob,
    SupportCase,
)
from backend.app.providers.sms import get_sms_provider
from backend.app.providers.telephony import get_telephony_provider

CHAIN_ORDER = ["whatsapp", "sms", "ai_call", "officer_task"]


def _in_quiet_hours(now: datetime | None = None) -> bool:
    current = (now or datetime.now()).time()
    parts = settings.quiet_hours.split("-")
    if len(parts) != 2:
        return False
    start_h, start_m = [int(x) for x in parts[0].split(":")]
    end_h, end_m = [int(x) for x in parts[1].split(":")]
    start_t = current.replace(hour=start_h, minute=start_m, second=0, microsecond=0)
    end_t = current.replace(hour=end_h, minute=end_m, second=0, microsecond=0)
    if start_t > end_t:
        return current >= start_t or current <= end_t
    return start_t <= current <= end_t


def _weekly_count(db: Session, farmer_id: int) -> int:
    since = datetime.now(timezone.utc) - timedelta(days=7)
    return (
        db.query(MessageLog)
        .filter(
            MessageLog.farmer_id == farmer_id,
            MessageLog.direction == "outbound",
            MessageLog.created_at >= since,
        )
        .count()
    )


def schedule_scheme_broadcast(
    db: Session,
    scheme_id: str,
    ignore_quiet_hours: bool = False,
) -> dict[str, Any]:
    if not ignore_quiet_hours and _in_quiet_hours():
        pass
    matches = (
        db.query(MatchRecord)
        .filter(
            MatchRecord.scheme_id == scheme_id,
            MatchRecord.status.in_(["eligible", "maybe"]),
        )
        .all()
    )
    schemes = {s["id"]: s for s in load_scheme_yamls(db)}
    scheme = schemes.get(scheme_id)
    scheme_name_en = scheme.get("name_en", scheme_id) if scheme else scheme_id
    scheme_name_kn = scheme.get("name_kn", scheme_id) if scheme else scheme_id

    created_jobs = 0
    skipped = 0
    now = datetime.now(timezone.utc)

    for match in matches:
        farmer = db.query(Farmer).filter(Farmer.id == match.farmer_id).first()
        if not farmer or farmer.status != "active" or farmer.consent_at is None:
            skipped += 1
            continue
        if _weekly_count(db, farmer.id) >= settings.weekly_message_cap:
            skipped += 1
            continue

        body = (
            f"ಕೃಷಿ ಸಹಾಯಕ ಸೂಚನೆ: {scheme_name_kn} ಯೋಜನೆಗೆ ನೀವು ಅರ್ಹರಾಗಿರಬಹುದು. ವಿವರಗಳಿಗೆ 'ನನ್ನ ಯೋಜನೆಗಳು' ಒತ್ತಿರಿ."
            if farmer.language == "kn"
            else f"Krishi Sahayak Alert: You may qualify for {scheme_name_en}. Reply 'My schemes' for checklist."
        )
        db.add(
            MessageLog(
                farmer_id=farmer.id,
                channel="whatsapp",
                direction="outbound",
                template_id=f"alert_{scheme_id}",
                body=body,
                delivery_status="sent",
            )
        )
        job = NotificationJob(
            scheme_id=scheme_id,
            farmer_id=farmer.id,
            step="whatsapp",
            state="waiting_read",
            attempts=1,
            next_run_at=now + timedelta(seconds=settings.demo_fallback_seconds),
        )
        db.add(job)
        created_jobs += 1

    db.add(
        AuditLog(
            actor="scheduler",
            action="broadcast_scheduled",
            entity_type="scheme",
            entity_id=scheme_id,
            details_json=json.dumps({"jobs_created": created_jobs, "skipped": skipped}),
        )
    )
    db.commit()
    return {"scheme_id": scheme_id, "jobs_created": created_jobs, "skipped": skipped}


def advance_fallback_jobs(db: Session, force_advance: bool = False) -> list[dict[str, Any]]:
    now = datetime.now(timezone.utc)
    jobs = (
        db.query(NotificationJob)
        .filter(NotificationJob.state.in_(["pending", "waiting_read"]))
        .all()
    )
    results: list[dict[str, Any]] = []
    sms_provider = get_sms_provider()
    telephony = get_telephony_provider()

    for job in jobs:
        farmer = db.query(Farmer).filter(Farmer.id == job.farmer_id).first()
        if not farmer or farmer.status != "active" or farmer.consent_at is None:
            job.state = "cancelled"
            continue

        unread_wa = (
            db.query(MessageLog)
            .filter(
                MessageLog.farmer_id == farmer.id,
                MessageLog.template_id == f"alert_{job.scheme_id}",
                MessageLog.read_at.isnot(None),
            )
            .first()
        )
        if unread_wa:
            job.state = "completed_read"
            results.append({"job_id": job.id, "farmer_id": farmer.id, "step": job.step, "state": "completed_read"})
            continue

        due_time = job.next_run_at
        if due_time.tzinfo is None:
            due_time = due_time.replace(tzinfo=timezone.utc)
        if not force_advance and due_time > now:
            continue

        idx = CHAIN_ORDER.index(job.step) if job.step in CHAIN_ORDER else 0
        if idx >= len(CHAIN_ORDER) - 1:
            job.state = "completed_escalated"
            continue

        next_step = CHAIN_ORDER[idx + 1]
        job.step = next_step
        job.attempts += 1

        if next_step == "sms":
            sms_text = f"Krishi Sahayak: Check scheme {job.scheme_id} at your Raitha Samparka Kendra or reply in WhatsApp."
            sms_provider.send_sms(farmer.phone, sms_text)
            db.add(
                MessageLog(
                    farmer_id=farmer.id,
                    channel="sms",
                    direction="outbound",
                    template_id=f"sms_{job.scheme_id}",
                    body=sms_text,
                    delivery_status="sent",
                )
            )
            job.next_run_at = now + timedelta(seconds=settings.demo_fallback_seconds)
        elif next_step == "ai_call":
            telephony.dial(farmer.phone, f"job-{job.id}")
            db.add(
                MessageLog(
                    farmer_id=farmer.id,
                    channel="ai_call",
                    direction="outbound",
                    template_id=f"call_{job.scheme_id}",
                    body=f"Automated AI voice reminder queued for scheme {job.scheme_id}",
                    delivery_status="queued",
                )
            )
            job.next_run_at = now + timedelta(seconds=settings.demo_fallback_seconds)
        elif next_step == "officer_task":
            db.add(
                SupportCase(
                    farmer_id=farmer.id,
                    transcript_json=json.dumps(
                        [{"sender": "system", "text": f"Farmer unreachable after WhatsApp, SMS, and AI call for {job.scheme_id} ({farmer.village}, {farmer.taluk})."}]
                    ),
                    status="open",
                )
            )
            job.state = "completed_escalated"

        db.add(
            AuditLog(
                actor="scheduler",
                action=f"fallback_{next_step}",
                entity_type="notification_job",
                entity_id=str(job.id),
            )
        )
        results.append({"job_id": job.id, "farmer_id": farmer.id, "step": job.step, "state": job.state})

    db.commit()
    return results
