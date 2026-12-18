import json
from datetime import datetime, timezone
from typing import Any, Optional
from sqlalchemy.orm import Session
from backend.app.db.models import AuditLog, ConsentLog, Farmer, FarmerProfile
from backend.app.providers.fruits import get_fruits_provider


def mask_phone(phone: str) -> str:
    digits = "".join(ch for ch in phone if ch.isdigit())
    if len(digits) >= 4:
        return f"XXXXXX{digits[-4:]}"
    return "XXXXXX"


def get_or_create_farmer(db: Session, phone: str) -> Farmer:
    digits = "".join(ch for ch in phone if ch.isdigit())[-10:] or phone
    farmer = db.query(Farmer).filter(Farmer.phone == digits).first()
    if farmer:
        return farmer
    farmer = Farmer(
        phone=digits,
        phone_masked=mask_phone(digits),
        language="kn",
        dialogue_state="LANGUAGE",
        dialogue_context_json="{}",
    )
    db.add(farmer)
    db.commit()
    db.refresh(farmer)
    return farmer


def record_consent(db: Session, farmer: Farmer, granted: bool, scope: str = "scheme_matching_and_alerts") -> None:
    now = datetime.now(timezone.utc)
    if granted:
        farmer.consent_at = now
        farmer.consent_scope = scope
        farmer.status = "active"
        action = "granted"
    else:
        farmer.consent_scope = ""
        farmer.status = "declined"
        action = "declined"
    db.add(ConsentLog(farmer_id=farmer.id, action=action, scope=scope))
    db.add(AuditLog(actor="farmer", action=f"consent_{action}", entity_type="farmer", entity_id=str(farmer.id)))
    db.commit()


def opt_out_farmer(db: Session, farmer: Farmer) -> None:
    farmer.status = "opted_out"
    db.add(ConsentLog(farmer_id=farmer.id, action="withdrawn", scope=farmer.consent_scope or "all"))
    db.add(AuditLog(actor="farmer", action="opt_out", entity_type="farmer", entity_id=str(farmer.id)))
    db.commit()


def delete_farmer_data(db: Session, farmer: Farmer) -> None:
    fid = farmer.id
    db.add(ConsentLog(farmer_id=fid, action="deleted", scope="all"))
    db.add(AuditLog(actor="farmer", action="data_deleted", entity_type="farmer", entity_id=str(fid)))
    if farmer.profile:
        db.delete(farmer.profile)
    farmer.name = "Deleted"
    farmer.village = ""
    farmer.hobli = ""
    farmer.taluk = ""
    farmer.district = ""
    farmer.status = "deleted"
    farmer.consent_at = None
    farmer.consent_scope = ""
    db.commit()


def try_hydrate_from_fruits(db: Session, farmer: Farmer) -> Optional[FarmerProfile]:
    provider = get_fruits_provider()
    record = provider.lookup_by_phone(farmer.phone)
    if not record:
        return None
    farmer.name = record.get("name", farmer.name)
    farmer.village = record.get("village", farmer.village)
    farmer.hobli = record.get("hobli", farmer.hobli)
    farmer.taluk = record.get("taluk", farmer.taluk)
    farmer.district = record.get("district", farmer.district)

    trust = {
        "land_acres": 2,
        "crops": 2,
        "category": 2,
        "age": 2,
        "irrigation": 2,
        "has_bank_account": 2,
        "has_enterprise": 2,
        "is_govt_employee": 2,
    }
    profile = farmer.profile or FarmerProfile(farmer_id=farmer.id)
    profile.land_acres = record.get("land_acres")
    profile.crops_json = json.dumps(record.get("crops", []))
    profile.category = record.get("category", "General")
    profile.gender = record.get("gender", "")
    profile.age = record.get("age")
    profile.irrigation = record.get("irrigation")
    profile.has_bank_account = record.get("has_bank_account")
    profile.has_enterprise = bool(record.get("has_enterprise", False))
    profile.is_govt_employee = bool(record.get("is_govt_employee", False))
    profile.source = "fruits"
    profile.trust_levels_json = json.dumps(trust)
    db.add(profile)
    db.add(AuditLog(actor="fruits", action="profile_hydrated", entity_type="farmer", entity_id=str(farmer.id)))
    db.commit()
    db.refresh(profile)
    return profile


def upsert_profile_fields(
    db: Session,
    farmer: Farmer,
    fields: dict[str, Any],
    source: str = "self_declared",
    trust_level: int = 1,
) -> FarmerProfile:
    profile = farmer.profile or FarmerProfile(farmer_id=farmer.id)
    trust = json.loads(profile.trust_levels_json or "{}")
    for key, val in fields.items():
        if key in ("name", "village", "hobli", "taluk", "district"):
            setattr(farmer, key, val)
            continue
        if key == "crops":
            profile.crops_json = json.dumps([str(c).strip().lower() for c in val])
            trust["crops"] = max(trust.get("crops", 0), trust_level)
        elif hasattr(profile, key):
            setattr(profile, key, val)
            trust[key] = max(trust.get(key, 0), trust_level)
    profile.source = source
    profile.trust_levels_json = json.dumps(trust)
    db.add(profile)
    db.add(AuditLog(actor=source, action="profile_updated", entity_type="farmer", entity_id=str(farmer.id)))
    db.commit()
    db.refresh(profile)
    return profile


def profile_to_dict(farmer: Farmer) -> dict[str, Any]:
    prof = farmer.profile
    if not prof:
        return {
            "farmer_id": farmer.id,
            "name": farmer.name,
            "taluk": farmer.taluk,
            "village": farmer.village,
            "crops": [],
            "trust_levels": {},
            "source": "none",
        }
    return {
        "farmer_id": farmer.id,
        "name": farmer.name,
        "village": farmer.village,
        "hobli": farmer.hobli,
        "taluk": farmer.taluk,
        "district": farmer.district,
        "land_acres": prof.land_acres,
        "crops": json.loads(prof.crops_json or "[]"),
        "category": prof.category,
        "gender": prof.gender,
        "age": prof.age,
        "irrigation": prof.irrigation,
        "has_bank_account": prof.has_bank_account,
        "has_enterprise": prof.has_enterprise,
        "is_govt_employee": prof.is_govt_employee,
        "source": prof.source,
        "trust_levels": json.loads(prof.trust_levels_json or "{}"),
    }
