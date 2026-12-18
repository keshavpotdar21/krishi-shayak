import json
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app.core.content import create_draft_content, review_content_item
from backend.app.core.eligibility import persist_matches_for_farmer, sync_schemes_to_db
from backend.app.core.profile import mask_phone
from backend.app.db.database import Base, SessionLocal, engine
from backend.app.db.models import (
    ApplicationRecord,
    ConsentLog,
    ContentItem,
    Farmer,
    FarmerProfile,
    MessageLog,
)

LOCATIONS = [
    ("Mandya", "Kiragavalu", "Kiragavalu"),
    ("Mandya", "Dudda", "Dudda"),
    ("Mandya", "Basaralu", "Basaralu"),
    ("Hassan", "Shantigrama", "Shantigrama"),
    ("Hassan", "Salagame", "Salagame"),
    ("Hassan", "Dudda", "Kattaya"),
    ("Tumakuru", "Hebbur", "Hebbur"),
    ("Tumakuru", "Gulur", "Gulur"),
    ("Tumakuru", "Urdigere", "Urdigere"),
]

FIRST_NAMES = [
    "Basavaraju", "Lakshmi", "Ramesh", "Manjunath", "Savitha", "Siddaraju",
    "Kavitha", "Nagaraju", "Shashikala", "Mahesh", "Geetha", "Prakash",
    "Puttaraju", "Anitha", "Shivanna", "Roopa", "Kumar", "Deepa", "Lokesh", "Suma",
]

CROP_SETS = [
    ["paddy", "ragi"],
    ["maize", "tur"],
    ["ragi", "groundnut"],
    ["paddy"],
    ["cotton", "maize"],
    ["potato"],
]


def run_seed(reset: bool = True) -> dict[str, int]:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if reset:
            for tbl in reversed(Base.metadata.sorted_tables):
                db.execute(tbl.delete())
            db.commit()

        sync_schemes_to_db(db)
        rng = random.Random(42)
        now = datetime.now(timezone.utc)
        created = 0

        for idx in range(1, 51):
            phone = f"900000{idx:04d}"
            district, hobli, village = LOCATIONS[(idx - 1) % len(LOCATIONS)]
            taluk = district
            lang = "kn" if idx % 4 != 0 else "en"
            consent_granted = idx != 50
            farmer = Farmer(
                phone=phone,
                phone_masked=mask_phone(phone),
                language=lang,
                name=f"{FIRST_NAMES[(idx - 1) % len(FIRST_NAMES)]} {idx}",
                village=village,
                hobli=hobli,
                taluk=taluk,
                district=district,
                consent_at=now if consent_granted else None,
                consent_scope="scheme_matching_and_alerts" if consent_granted else "",
                status="active" if consent_granted else "declined",
                dialogue_state="MENU" if consent_granted else "LANGUAGE",
            )
            db.add(farmer)
            db.flush()

            if consent_granted:
                db.add(ConsentLog(farmer_id=farmer.id, action="granted", scope="scheme_matching_and_alerts"))

            source = "fruits" if idx % 3 != 0 else "self_declared"
            t_lvl = 2 if source == "fruits" else 1
            land = round(rng.choice([0.0, 0.8, 1.5, 2.2, 3.5, 4.0]), 1)
            has_bank = idx % 7 != 0
            irrigation = "rainfed" if idx % 2 == 1 else "irrigated"
            crops = CROP_SETS[idx % len(CROP_SETS)]
            has_enterprise = idx % 5 == 0
            is_govt = idx % 17 == 0

            trust = {
                f: t_lvl
                for f in ("land_acres", "crops", "age", "irrigation", "has_bank_account", "has_enterprise", "is_govt_employee")
            }
            prof = FarmerProfile(
                farmer_id=farmer.id,
                land_acres=land,
                crops_json=json.dumps(crops),
                category=rng.choice(["General", "OBC", "SC", "ST"]),
                gender="F" if idx % 3 == 0 else "M",
                age=rng.randint(22, 62),
                irrigation=irrigation,
                has_bank_account=has_bank,
                has_enterprise=has_enterprise,
                is_govt_employee=is_govt,
                source=source,
                trust_levels_json=json.dumps(trust),
            )
            db.add(prof)
            db.flush()
            persist_matches_for_farmer(db, farmer)

            if idx <= 12:
                db.add(
                    MessageLog(
                        farmer_id=farmer.id,
                        channel="whatsapp",
                        direction="outbound",
                        template_id="alert_pm-kisan",
                        body="Sample proactive alert",
                        delivery_status="sent",
                    )
                )
            if idx <= 6:
                db.add(
                    ApplicationRecord(
                        farmer_id=farmer.id,
                        scheme_id="pm-kisan",
                        status="in_progress" if idx % 2 == 0 else "submitted",
                    )
                )
            created += 1

        draft_kn = create_draft_content(db, scheme_id="pm-kisan", lang="kn", content_type="video")
        draft_en = create_draft_content(db, scheme_id="krishi-bhagya", lang="kn", content_type="script")
        approved_item = create_draft_content(db, scheme_id="pmfby", lang="kn", content_type="video")
        review_content_item(db, item_id=approved_item.id, approved=True, officer_name="officer")

        db.commit()
        return {"farmers_seeded": created, "draft_items": 2, "approved_items": 1}
    finally:
        db.close()


if __name__ == "__main__":
    summary = run_seed(reset=True)
    print(json.dumps(summary, indent=2))
