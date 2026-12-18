import json
from pathlib import Path
from typing import Any
import yaml
from sqlalchemy.orm import Session
from backend.app.config import settings
from backend.app.core.profile import profile_to_dict
from backend.app.db.models import Farmer, MatchRecord, SchemeRecord


def load_scheme_yamls(db: Session | None = None) -> list[dict[str, Any]]:
    schemes: list[dict[str, Any]] = []
    if db is not None:
        rows = db.query(SchemeRecord).order_by(SchemeRecord.id).all()
        if rows:
            for row in rows:
                data = yaml.safe_load(row.yaml_content)
                if isinstance(data, dict):
                    schemes.append(data)
            return schemes
    for path in sorted(Path(settings.schemes_dir).glob("*.yaml")):
        with path.open("r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle)
        if isinstance(data, dict):
            schemes.append(data)
    return schemes


def sync_schemes_to_db(db: Session) -> list[dict[str, Any]]:
    schemes: list[dict[str, Any]] = []
    for path in sorted(Path(settings.schemes_dir).glob("*.yaml")):
        raw = path.read_text(encoding="utf-8")
        data = yaml.safe_load(raw)
        if not isinstance(data, dict):
            continue
        schemes.append(data)
        existing = db.query(SchemeRecord).filter(SchemeRecord.id == data["id"]).first()
        if existing:
            existing.name_en = data.get("name_en", data["id"])
            existing.name_kn = data.get("name_kn", data["id"])
            existing.department = data.get("department", "")
            existing.source_url = data.get("source_url", "")
            existing.last_verified = str(data.get("last_verified", ""))
            existing.verify = bool(data.get("verify", True))
            existing.yaml_content = raw
        else:
            db.add(
                SchemeRecord(
                    id=data["id"],
                    name_en=data.get("name_en", data["id"]),
                    name_kn=data.get("name_kn", data["id"]),
                    department=data.get("department", ""),
                    source_url=data.get("source_url", ""),
                    last_verified=str(data.get("last_verified", "")),
                    verify=bool(data.get("verify", True)),
                    yaml_content=raw,
                )
            )
    db.commit()
    return schemes


def _compare(actual: Any, op: str, expected: Any) -> bool:
    if op == ">":
        return float(actual) > float(expected)
    if op == ">=":
        return float(actual) >= float(expected)
    if op == "<":
        return float(actual) < float(expected)
    if op == "<=":
        return float(actual) <= float(expected)
    if op == "==":
        if isinstance(actual, str) and isinstance(expected, str):
            return actual.strip().lower() == expected.strip().lower()
        return actual == expected
    if op == "!=":
        return actual != expected
    if op == "in":
        return actual in expected
    if op == "intersects":
        actual_set = {str(x).strip().lower() for x in (actual or [])}
        expected_set = {str(x).strip().lower() for x in (expected or [])}
        return len(actual_set & expected_set) > 0
    return False


def _load_bundles() -> dict[str, list[str]]:
    path = settings.synthetic_dir / "bundles.json"
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def evaluate_scheme(profile: dict[str, Any], scheme: dict[str, Any], lang: str = "en") -> dict[str, Any]:
    rules = scheme.get("rules", {})
    all_rules = rules.get("all", []) or []
    any_rules = rules.get("any", []) or []
    none_rules = rules.get("none", []) or []

    reasons_met: list[str] = []
    reasons_failed: list[str] = []
    missing_fields: list[str] = []
    evaluated_fields: list[str] = []
    label_key = "label_kn" if lang == "kn" else "label_en"

    for rule in all_rules:
        field = rule["field"]
        label = rule.get(label_key) or rule.get("label_en") or field
        val = profile.get(field)
        if val is None or (isinstance(val, list) and len(val) == 0):
            missing_fields.append(field)
            reasons_failed.append(label)
            continue
        evaluated_fields.append(field)
        if _compare(val, rule["op"], rule["value"]):
            reasons_met.append(label)
        else:
            reasons_failed.append(label)

    if any_rules:
        any_passed = False
        any_missing = True
        any_labels: list[str] = []
        for rule in any_rules:
            field = rule["field"]
            label = rule.get(label_key) or rule.get("label_en") or field
            any_labels.append(label)
            val = profile.get(field)
            if val is not None and not (isinstance(val, list) and len(val) == 0):
                any_missing = False
                evaluated_fields.append(field)
                if _compare(val, rule["op"], rule["value"]):
                    any_passed = True
                    reasons_met.append(label)
                    break
        if not any_passed:
            if any_missing:
                missing_fields.append(any_rules[0]["field"])
            reasons_failed.append(any_labels[0])

    for rule in none_rules:
        field = rule["field"]
        label = rule.get(label_key) or rule.get("label_en") or field
        val = profile.get(field)
        if val is None:
            evaluated_fields.append(field)
            reasons_met.append(label)
            continue
        evaluated_fields.append(field)
        if _compare(val, rule["op"], rule["value"]):
            reasons_failed.append(label)
        else:
            reasons_met.append(label)

    trust_levels: dict[str, int] = profile.get("trust_levels", {}) or {}
    min_trust = 3
    for fld in evaluated_fields:
        min_trust = min(min_trust, int(trust_levels.get(fld, 1)))
    if not evaluated_fields:
        min_trust = 1

    fail_count = len(reasons_failed)
    one_step_away = ""
    if fail_count == 0:
        if min_trust >= 2:
            status = "eligible"
            confidence = 0.95
        else:
            status = "maybe"
            confidence = 0.72
    elif fail_count == 1:
        status = "near_miss"
        confidence = 0.55
        one_step_away = reasons_failed[0]
    else:
        status = "not_eligible"
        confidence = 0.2

    bundles = _load_bundles().get(scheme["id"], [])
    return {
        "scheme_id": scheme["id"],
        "name_en": scheme.get("name_en", scheme["id"]),
        "name_kn": scheme.get("name_kn", scheme["id"]),
        "department": scheme.get("department", ""),
        "verify": bool(scheme.get("verify", True)),
        "last_verified": str(scheme.get("last_verified", "")),
        "source_url": scheme.get("source_url", ""),
        "benefit_summary": scheme.get("benefit_summary_kn" if lang == "kn" else "benefit_summary", ""),
        "status": status,
        "reasons_met": reasons_met,
        "reasons_failed": reasons_failed,
        "missing_fields": list(dict.fromkeys(missing_fields)),
        "one_step_away": one_step_away,
        "documents": scheme.get("documents", []),
        "deadlines": scheme.get("deadlines", []),
        "apply_steps": scheme.get("apply_steps_kn" if lang == "kn" else "apply_steps_en", []),
        "bundles": bundles,
        "confidence": confidence,
        "min_trust_level": min_trust,
    }


def evaluate_all_schemes(
    profile: dict[str, Any],
    schemes: list[dict[str, Any]],
    lang: str = "en",
) -> list[dict[str, Any]]:
    order = {"eligible": 0, "maybe": 1, "near_miss": 2, "not_eligible": 3}
    results = [evaluate_scheme(profile, s, lang=lang) for s in schemes]
    results.sort(key=lambda item: (order.get(item["status"], 9), -item["confidence"]))
    return results


def persist_matches_for_farmer(db: Session, farmer: Farmer) -> list[dict[str, Any]]:
    schemes = load_scheme_yamls(db)
    prof = profile_to_dict(farmer)
    results = evaluate_all_schemes(prof, schemes, lang=farmer.language or "kn")
    db.query(MatchRecord).filter(MatchRecord.farmer_id == farmer.id).delete()
    for item in results:
        db.add(
            MatchRecord(
                farmer_id=farmer.id,
                scheme_id=item["scheme_id"],
                status=item["status"],
                reasons_json=json.dumps({"met": item["reasons_met"], "failed": item["reasons_failed"]}, ensure_ascii=False),
                missing_json=json.dumps(item["missing_fields"]),
                confidence=item["confidence"],
            )
        )
    db.commit()
    return results
