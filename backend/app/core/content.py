from typing import Any
from sqlalchemy.orm import Session
from backend.app.core.eligibility import load_scheme_yamls
from backend.app.db.models import AuditLog, ContentItem


def build_scheme_script(scheme: dict[str, Any], lang: str = "kn") -> str:
    docs = ", ".join(scheme.get("documents", [])[:3])
    deadlines = ", ".join(scheme.get("deadlines", [])[:1]) or ("Official portal" if lang == "en" else "ಅಧಿಕೃತ ಜಾಲತಾಣ")
    if lang == "kn":
        name = scheme.get("name_kn", scheme["id"])
        benefit = scheme.get("benefit_summary_kn", scheme.get("benefit_summary", ""))
        steps = " ".join(scheme.get("apply_steps_kn", [])[:2])
        return (
            f"ನಮಸ್ಕಾರ ರೈತ ಬಾಂಧವರೇ! ಯೋಜನೆ: {name}. "
            f"ವಿವರ: {benefit} "
            f"ಅಗತ್ಯ ದಾಖಲೆಗಳು: {docs}. "
            f"ಕೊನೆಯ ದಿನಾಂಕ: {deadlines}. "
            f"ಅರ್ಜಿ ವಿಧಾನ: {steps} "
            "ನೆನಪಿಡಿ: ಕೃಷಿ ಸಹಾಯಕ ಎಂದಿಗೂ ಹಣ ಅಥವಾ ಒಟಿಪಿ ಕೇಳುವುದಿಲ್ಲ."
        )
    name = scheme.get("name_en", scheme["id"])
    benefit = scheme.get("benefit_summary", "")
    steps = " ".join(scheme.get("apply_steps_en", [])[:2])
    return (
        f"Hello farmers! Scheme: {name}. "
        f"Summary: {benefit} "
        f"Documents needed: {docs}. "
        f"Timeline: {deadlines}. "
        f"How to apply: {steps} "
        "Safety reminder: Krishi Sahayak never asks for money or OTPs."
    )


def create_draft_content(db: Session, scheme_id: str, lang: str = "kn", content_type: str = "script") -> ContentItem:
    schemes = {s["id"]: s for s in load_scheme_yamls(db)}
    scheme = schemes.get(scheme_id)
    if not scheme:
        raise ValueError(f"Unknown scheme: {scheme_id}")
    draft = build_scheme_script(scheme, lang=lang)
    item = ContentItem(
        scheme_id=scheme_id,
        type=content_type,
        lang=lang,
        draft=draft,
        status="draft",
    )
    db.add(item)
    db.add(AuditLog(actor="content", action="draft_created", entity_type="scheme", entity_id=scheme_id))
    db.commit()
    db.refresh(item)
    return item


def review_content_item(
    db: Session,
    item_id: int,
    approved: bool,
    officer_name: str = "officer",
    edited_draft: str | None = None,
) -> ContentItem:
    item = db.query(ContentItem).filter(ContentItem.id == item_id).first()
    if not item:
        raise ValueError(f"Content item {item_id} not found")
    if edited_draft is not None:
        item.draft = edited_draft
    item.status = "approved" if approved else "rejected"
    item.approved_by = officer_name
    db.add(
        AuditLog(
            actor=officer_name,
            action="content_approved" if approved else "content_rejected",
            entity_type="content_item",
            entity_id=str(item.id),
        )
    )
    db.commit()
    db.refresh(item)
    return item
