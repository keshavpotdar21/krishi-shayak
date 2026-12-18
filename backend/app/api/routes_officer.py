import json
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from backend.app.config import settings
from backend.app.core.content import create_draft_content, review_content_item
from backend.app.core.notifier import advance_fallback_jobs, schedule_scheme_broadcast
from backend.app.core.video import generate_scheme_video
from backend.app.db.database import get_db
from backend.app.db.models import (
    ApplicationRecord,
    AuditLog,
    ConsentLog,
    ContentItem,
    Farmer,
    MatchRecord,
    MessageLog,
    NotificationJob,
    SupportCase,
)

router = APIRouter(prefix="/api/officer", tags=["officer"])


class OfficerLoginIn(BaseModel):
    username: str
    password: str


class ContentCreateIn(BaseModel):
    scheme_id: str
    lang: str = "kn"
    type: str = "script"


class ContentApproveIn(BaseModel):
    approved: bool = True
    officer_name: str = "officer"
    edited_draft: Optional[str] = None


class BroadcastIn(BaseModel):
    scheme_id: str
    ignore_quiet_hours: bool = True


class CaseReplyIn(BaseModel):
    reply: str
    close_case: bool = True
    officer_name: str = "officer"


@router.post("/login")
def officer_login(payload: OfficerLoginIn):
    if payload.username == settings.officer_user and payload.password == settings.officer_password:
        return {"authenticated": True, "officer": payload.username}
    raise HTTPException(status_code=401, detail="Invalid officer credentials")


@router.get("/coverage")
def coverage_view(taluk: str = "", scheme: str = "", db: Session = Depends(get_db)):
    farmers_q = db.query(Farmer).filter(Farmer.status != "deleted")
    if taluk:
        farmers_q = farmers_q.filter(Farmer.taluk.ilike(taluk))
    farmers = farmers_q.all()

    buckets: dict[tuple[str, str, str], dict] = {}
    for f in farmers:
        key = (f.taluk or "Unknown", f.hobli or "Unknown", f.village or "Unknown")
        if key not in buckets:
            buckets[key] = {
                "taluk": key[0],
                "hobli": key[1],
                "village": key[2],
                "registered": 0,
                "eligible_uninformed": 0,
                "informed": 0,
                "applications_started": 0,
            }
        buckets[key]["registered"] += 1

        match_q = db.query(MatchRecord).filter(
            MatchRecord.farmer_id == f.id,
            MatchRecord.status.in_(["eligible", "maybe"]),
        )
        if scheme:
            match_q = match_q.filter(MatchRecord.scheme_id == scheme)
        has_eligible = match_q.count() > 0

        msg_q = db.query(MessageLog).filter(MessageLog.farmer_id == f.id, MessageLog.direction == "outbound")
        if scheme:
            msg_q = msg_q.filter(MessageLog.template_id.ilike(f"%{scheme}%"))
        is_informed = msg_q.count() > 0

        app_q = db.query(ApplicationRecord).filter(
            ApplicationRecord.farmer_id == f.id,
            ApplicationRecord.status != "not_started",
        )
        if scheme:
            app_q = app_q.filter(ApplicationRecord.scheme_id == scheme)
        has_app = app_q.count() > 0

        if has_eligible and not is_informed:
            buckets[key]["eligible_uninformed"] += 1
        if is_informed:
            buckets[key]["informed"] += 1
        if has_app:
            buckets[key]["applications_started"] += 1

    rows = sorted(buckets.values(), key=lambda r: (-r["eligible_uninformed"], r["taluk"], r["village"]))
    return {
        "rows": rows,
        "totals": {
            "registered": sum(r["registered"] for r in rows),
            "eligible_uninformed": sum(r["eligible_uninformed"] for r in rows),
            "informed": sum(r["informed"] for r in rows),
            "applications_started": sum(r["applications_started"] for r in rows),
        },
        "research_context": {
            "fruits_farmers": "1 crore+ farmers in FRUITS",
            "receiving_at_least_one_pct": 56.13,
            "left_out_estimate": "approx. 43.87 lakh farmers left out (placeholder citation - verify with KSDA report)",
        },
    }


@router.get("/content")
def list_content(db: Session = Depends(get_db)):
    items = db.query(ContentItem).order_by(ContentItem.id.desc()).all()
    return {
        "items": [
            {
                "id": it.id,
                "scheme_id": it.scheme_id,
                "type": it.type,
                "lang": it.lang,
                "draft": it.draft,
                "status": it.status,
                "approved_by": it.approved_by,
                "media_path": it.media_path,
            }
            for it in items
        ]
    }


@router.post("/content")
def create_content(payload: ContentCreateIn, db: Session = Depends(get_db)):
    try:
        it = create_draft_content(db, scheme_id=payload.scheme_id, lang=payload.lang, content_type=payload.type)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return {
        "id": it.id,
        "scheme_id": it.scheme_id,
        "type": it.type,
        "lang": it.lang,
        "draft": it.draft,
        "status": it.status,
    }


@router.post("/content/{content_id}/approve")
def approve_content(content_id: int, payload: ContentApproveIn, db: Session = Depends(get_db)):
    try:
        it = review_content_item(
            db,
            item_id=content_id,
            approved=payload.approved,
            officer_name=payload.officer_name,
            edited_draft=payload.edited_draft,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return {
        "id": it.id,
        "scheme_id": it.scheme_id,
        "status": it.status,
        "approved_by": it.approved_by,
        "draft": it.draft,
    }


@router.post("/content/{content_id}/video")
def create_content_video(content_id: int, db: Session = Depends(get_db)):
    try:
        media_path = generate_scheme_video(db, content_item_id=content_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"content_id": content_id, "media_path": media_path}


@router.post("/broadcast")
def trigger_broadcast(payload: BroadcastIn, db: Session = Depends(get_db)):
    return schedule_scheme_broadcast(db, scheme_id=payload.scheme_id, ignore_quiet_hours=payload.ignore_quiet_hours)


@router.post("/broadcast/advance")
def advance_broadcast(force: bool = True, db: Session = Depends(get_db)):
    updates = advance_fallback_jobs(db, force_advance=force)
    return {"updated": updates}


@router.get("/jobs")
def list_jobs(db: Session = Depends(get_db)):
    jobs = db.query(NotificationJob).order_by(NotificationJob.id.desc()).limit(100).all()
    return {
        "jobs": [
            {
                "id": j.id,
                "scheme_id": j.scheme_id,
                "farmer_id": j.farmer_id,
                "step": j.step,
                "state": j.state,
                "attempts": j.attempts,
            }
            for j in jobs
        ]
    }


@router.get("/cases")
def list_cases(db: Session = Depends(get_db)):
    cases = db.query(SupportCase).order_by(SupportCase.id.desc()).all()
    out = []
    for c in cases:
        farmer = db.query(Farmer).filter(Farmer.id == c.farmer_id).first()
        out.append(
            {
                "id": c.id,
                "farmer_id": c.farmer_id,
                "farmer_name": farmer.name if farmer else "",
                "phone_masked": farmer.phone_masked if farmer else "",
                "taluk": farmer.taluk if farmer else "",
                "transcript": json.loads(c.transcript_json or "[]"),
                "status": c.status,
                "resolution": c.resolution,
            }
        )
    return {"cases": out}


@router.post("/cases/{case_id}/reply")
def reply_case(case_id: int, payload: CaseReplyIn, db: Session = Depends(get_db)):
    case = db.query(SupportCase).filter(SupportCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    transcript = json.loads(case.transcript_json or "[]")
    transcript.append({"sender": payload.officer_name, "text": payload.reply})
    case.transcript_json = json.dumps(transcript, ensure_ascii=False)
    case.resolution = payload.reply
    case.status = "closed" if payload.close_case else "in_progress"
    db.add(
        MessageLog(
            farmer_id=case.farmer_id,
            channel="officer",
            direction="outbound",
            template_id=f"case_{case.id}",
            body=payload.reply,
            delivery_status="sent",
        )
    )
    db.add(AuditLog(actor=payload.officer_name, action="case_replied", entity_type="case", entity_id=str(case.id)))
    db.commit()
    return {"id": case.id, "status": case.status, "transcript": transcript}


@router.get("/audit")
def list_audit(db: Session = Depends(get_db)):
    consents = db.query(ConsentLog).order_by(ConsentLog.id.desc()).limit(50).all()
    messages = db.query(MessageLog).order_by(MessageLog.id.desc()).limit(50).all()
    audits = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(50).all()
    return {
        "consents": [
            {"id": c.id, "farmer_id": c.farmer_id, "action": c.action, "scope": c.scope, "created_at": c.created_at.isoformat()}
            for c in consents
        ],
        "messages": [
            {
                "id": m.id,
                "farmer_id": m.farmer_id,
                "channel": m.channel,
                "direction": m.direction,
                "body": m.body,
                "delivery_status": m.delivery_status,
                "read_at": m.read_at.isoformat() if m.read_at else None,
            }
            for m in messages
        ],
        "audits": [
            {"id": a.id, "actor": a.actor, "action": a.action, "entity_type": a.entity_type, "entity_id": a.entity_id}
            for a in audits
        ],
    }
