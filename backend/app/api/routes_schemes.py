import yaml
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from backend.app.config import settings
from backend.app.core.eligibility import load_scheme_yamls, sync_schemes_to_db
from backend.app.db.database import get_db
from backend.app.db.models import AuditLog, SchemeRecord

router = APIRouter(prefix="/api", tags=["schemes"])


class SchemeYamlUpdateIn(BaseModel):
    yaml_content: str


@router.get("/schemes")
def get_schemes(db: Session = Depends(get_db)):
    schemes = load_scheme_yamls(db)
    if not schemes:
        schemes = sync_schemes_to_db(db)
    rows = {r.id: r.yaml_content for r in db.query(SchemeRecord).all()}
    return {
        "schemes": [
            {**s, "yaml_content": rows.get(s["id"], "")}
            for s in schemes
        ]
    }


@router.put("/schemes/{scheme_id}")
def update_scheme(scheme_id: str, payload: SchemeYamlUpdateIn, db: Session = Depends(get_db)):
    try:
        parsed = yaml.safe_load(payload.yaml_content)
    except yaml.YAMLError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid YAML: {exc}")
    if not isinstance(parsed, dict) or parsed.get("id") != scheme_id:
        raise HTTPException(status_code=400, detail="YAML must be a mapping with matching id")

    yaml_path = settings.schemes_dir / f"{scheme_id}.yaml"
    yaml_path.write_text(payload.yaml_content, encoding="utf-8")

    rec = db.query(SchemeRecord).filter(SchemeRecord.id == scheme_id).first()
    if rec:
        rec.name_en = parsed.get("name_en", scheme_id)
        rec.name_kn = parsed.get("name_kn", scheme_id)
        rec.department = parsed.get("department", "")
        rec.source_url = parsed.get("source_url", "")
        rec.last_verified = str(parsed.get("last_verified", ""))
        rec.verify = bool(parsed.get("verify", True))
        rec.yaml_content = payload.yaml_content
    else:
        rec = SchemeRecord(
            id=scheme_id,
            name_en=parsed.get("name_en", scheme_id),
            name_kn=parsed.get("name_kn", scheme_id),
            department=parsed.get("department", ""),
            source_url=parsed.get("source_url", ""),
            last_verified=str(parsed.get("last_verified", "")),
            verify=bool(parsed.get("verify", True)),
            yaml_content=payload.yaml_content,
        )
        db.add(rec)
    db.add(AuditLog(actor="officer", action="scheme_updated", entity_type="scheme", entity_id=scheme_id))
    db.commit()
    return {"status": "updated", "scheme": parsed}
