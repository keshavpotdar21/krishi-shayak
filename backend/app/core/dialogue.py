import json
from typing import Any
from sqlalchemy.orm import Session
from backend.app.core.eligibility import persist_matches_for_farmer
from backend.app.core.explain import explain_match
from backend.app.core.extras import find_nearest_outlets, get_harvest_plan, get_market_prices, get_weather_alert
from backend.app.core.i18n import t
from backend.app.core.profile import (
    delete_farmer_data,
    opt_out_farmer,
    record_consent,
    try_hydrate_from_fruits,
    upsert_profile_fields,
)
from backend.app.core.rag import answer_question
from backend.app.db.models import AuditLog, Farmer, SupportCase

KN_DIGITS = str.maketrans("೦೧೨೩೪೫೬೭೮೯", "0123456789")

KN_CROP_MAP = {
    "ಭತ್ತ": "paddy",
    "ಅಕ್ಕಿ": "paddy",
    "ರಾಗಿ": "ragi",
    "ಮೆಕ್ಕೆಜೋಳ": "maize",
    "ಜೋಳ": "maize",
    "ಶೇಂಗಾ": "groundnut",
    "ಕಡಲೆಕಾಯಿ": "groundnut",
    "ನೆಲಗಡಲೆ": "groundnut",
    "ತೊಗರಿ": "tur",
    "ಹತ್ತಿ": "cotton",
    "ಆಲೂಗಡ್ಡೆ": "potato",
    "ಕಬ್ಬು": "sugarcane",
}

KN_TALUK_MAP = {
    "ಮಂಡ್ಯ": "Mandya",
    "ಹಾಸನ": "Hassan",
    "ತುಮಕೂರು": "Tumakuru",
}


def normalize_digits(text: str) -> str:
    return (text or "").translate(KN_DIGITS)


def normalize_crops(raw: str | list[str]) -> list[str]:
    if isinstance(raw, list):
        items = raw
    else:
        items = [c.strip() for c in raw.replace(";", ",").replace("ಮತ್ತು", ",").split(",")]
    out: list[str] = []
    for item in items:
        tok = item.strip().lower()
        if not tok:
            continue
        mapped = KN_CROP_MAP.get(item.strip(), KN_CROP_MAP.get(tok, tok))
        if mapped not in out:
            out.append(mapped)
    return out or ["paddy"]


def normalize_taluk(raw: str) -> str:
    cleaned = (raw or "").strip()
    if cleaned in KN_TALUK_MAP:
        return KN_TALUK_MAP[cleaned]
    for k, v in KN_TALUK_MAP.items():
        if k in cleaned:
            return v
    return cleaned or "Mandya"


def normalize_irrigation(raw: str) -> str:
    lower = (raw or "").strip().lower()
    if "irrig" in lower or "ನೀರಾವರಿ" in raw:
        return "irrigated"
    return "rainfed"


def _menu_response(farmer: Farmer, prefix_text: str = "") -> dict[str, Any]:
    lang = farmer.language or "kn"
    farmer.dialogue_state = "MENU"
    prompt = t("menu_prompt", lang)
    text = f"{prefix_text}\n\n{prompt}" if prefix_text else prompt
    return {
        "text": text[:300],
        "buttons": t("menu_buttons", lang),
        "state": "MENU",
        "language": lang,
    }


def _create_handoff_case(db: Session, farmer: Farmer, question: str) -> SupportCase:
    case = SupportCase(
        farmer_id=farmer.id,
        transcript_json=json.dumps([{"sender": "farmer", "text": question}], ensure_ascii=False),
        status="open",
    )
    db.add(case)
    db.add(AuditLog(actor="dialogue", action="officer_handoff", entity_type="farmer", entity_id=str(farmer.id)))
    db.commit()
    db.refresh(case)
    return case


def _format_schemes_reply(db: Session, farmer: Farmer) -> dict[str, Any]:
    lang = farmer.language or "kn"
    matches = persist_matches_for_farmer(db, farmer)
    if not matches:
        return {"text": t("no_schemes", lang), "buttons": t("menu_buttons", lang), "matches": [], "state": "MY_SCHEMES", "language": lang}
    lines: list[str] = []
    buttons: list[str] = []
    for idx, m in enumerate(matches[:5], start=1):
        name = m["name_kn"] if lang == "kn" else m["name_en"]
        status_map_kn = {"eligible": "ಅರ್ಹ", "maybe": "ಅರ್ಹರಾಗಿರಬಹುದು", "near_miss": "1 ಹೆಜ್ಜೆ ದೂರ", "not_eligible": "ಅರ್ಹರಲ್ಲ"}
        st_lbl = status_map_kn.get(m["status"], m["status"]) if lang == "kn" else m["status"].replace("_", " ").upper()
        lines.append(f"{idx}. {name} [{st_lbl}]")
        buttons.append(f"{idx}. {m['scheme_id']}")
    buttons.append("Menu" if lang == "en" else "ಮೆನು")
    explanations = [
        {
            "scheme_id": m["scheme_id"],
            "status": m["status"],
            "explanation": explain_match(m, lang=lang),
            "documents": m["documents"],
            "apply_steps": m["apply_steps"],
            "one_step_away": m["one_step_away"],
            "bundles": m["bundles"],
            "verify": m["verify"],
        }
        for m in matches
    ]
    farmer.dialogue_state = "SCHEME_DETAIL"
    return {
        "text": "\n".join(lines)[:300],
        "buttons": buttons,
        "matches": explanations,
        "state": "SCHEME_DETAIL",
        "language": lang,
    }


def _format_single_scheme(db: Session, farmer: Farmer, text: str) -> dict[str, Any] | None:
    lang = farmer.language or "kn"
    matches = persist_matches_for_farmer(db, farmer)
    norm_num = normalize_digits(text).strip()
    lower = norm_num.lower()
    chosen = None
    for idx, m in enumerate(matches, start=1):
        if m["scheme_id"] in lower or lower.startswith(f"{idx}.") or lower == str(idx):
            chosen = m
            break
    if not chosen:
        return None
    exp = explain_match(chosen, lang=lang)
    docs = ", ".join(chosen["documents"][:3])
    steps = " | ".join(chosen["apply_steps"][:2])
    body = f"{exp}\nದಾಖಲೆಗಳು: {docs}\nಹಂತಗಳು: {steps}" if lang == "kn" else f"{exp}\nDocs: {docs}\nSteps: {steps}"
    return {
        "text": body[:300],
        "buttons": t("menu_buttons", lang),
        "matches": [
            {
                "scheme_id": chosen["scheme_id"],
                "status": chosen["status"],
                "explanation": exp,
                "documents": chosen["documents"],
                "apply_steps": chosen["apply_steps"],
                "one_step_away": chosen["one_step_away"],
                "bundles": chosen["bundles"],
                "verify": chosen["verify"],
            }
        ],
        "state": "SCHEME_DETAIL",
        "language": lang,
    }


def handle_dialogue_turn(
    db: Session,
    farmer: Farmer,
    text: str,
    lat: float | None = None,
    lon: float | None = None,
) -> dict[str, Any]:
    raw = (text or "").strip()
    norm = normalize_digits(raw)
    lower = norm.lower()
    lang = farmer.language or "kn"

    if lower in ("stop", "ನಿಲ್ಲಿಸಿ", "unsubscribe"):
        opt_out_farmer(db, farmer)
        return {"text": t("stopped", lang), "buttons": ["START"], "state": farmer.dialogue_state, "language": lang}

    if lower in ("delete my data", "delete data", "ನನ್ನ ಮಾಹಿತಿ ಅಳಿಸಿ"):
        delete_farmer_data(db, farmer)
        farmer.dialogue_state = "LANGUAGE"
        db.commit()
        return {"text": t("deleted", lang), "buttons": t("lang_buttons", lang), "state": "LANGUAGE", "language": lang}

    if lower in ("start", "restart", "reset", "hi", "hello", "ನಮಸ್ಕಾರ") and farmer.status == "opted_out":
        farmer.status = "active"
        db.commit()

    if raw in ("ಕನ್ನಡ", "kn", "kannada") and farmer.dialogue_state != "LANGUAGE":
        farmer.language = "kn"
        db.commit()
        return _menu_response(farmer, "ಭಾಷೆಯನ್ನು ಕನ್ನಡಕ್ಕೆ ಬದಲಾಯಿಸಲಾಗಿದೆ.")

    if lower in ("english", "en") and farmer.dialogue_state != "LANGUAGE":
        farmer.language = "en"
        db.commit()
        return _menu_response(farmer, "Language switched to English.")

    if lat is not None and lon is not None:
        outlets = find_nearest_outlets(taluk=farmer.taluk, lat=lat, lon=lon)
        lines = [f"{o['name']} ({o['distance_km']} km) - {o['address']}" for o in outlets]
        return _menu_response(farmer, "\n".join(lines))

    state = farmer.dialogue_state or "LANGUAGE"
    ctx = json.loads(farmer.dialogue_context_json or "{}")

    if state == "LANGUAGE":
        if norm in ("ಕನ್ನಡ", "1", "kn", "kannada") or "ಕನ್ನಡ" in raw:
            farmer.language = "kn"
            farmer.dialogue_state = "CONSENT"
            db.commit()
            return {"text": t("consent_prompt", "kn"), "buttons": [t("yes", "kn"), t("no", "kn")], "state": "CONSENT", "language": "kn"}
        if lower in ("english", "2", "en") or "english" in lower:
            farmer.language = "en"
            farmer.dialogue_state = "CONSENT"
            db.commit()
            return {"text": t("consent_prompt", "en"), "buttons": [t("yes", "en"), t("no", "en")], "state": "CONSENT", "language": "en"}
        return {"text": t("welcome", lang), "buttons": t("lang_buttons", lang), "state": "LANGUAGE", "language": lang}

    if state == "CONSENT":
        if lower in ("yes", "y", "ಹೌದು", "1", "ok") or "ಹೌದು" in raw:
            record_consent(db, farmer, granted=True)
            farmer.dialogue_state = "OTP"
            db.commit()
            return {"text": f"{t('otp_prompt', lang)} {t('scam_notice', lang)}"[:300], "buttons": ["1234"], "state": "OTP", "language": lang}
        if lower in ("no", "n", "ಇಲ್ಲ", "2") or "ಇಲ್ಲ" in raw:
            record_consent(db, farmer, granted=False)
            farmer.dialogue_state = "LANGUAGE"
            db.commit()
            return {"text": t("consent_declined", lang), "buttons": t("lang_buttons", lang), "state": "LANGUAGE", "language": lang}
        return {"text": t("consent_prompt", lang), "buttons": [t("yes", lang), t("no", lang)], "state": "CONSENT", "language": lang}

    if state == "OTP":
        if norm == "1234":
            hydrated = try_hydrate_from_fruits(db, farmer)
            if hydrated:
                persist_matches_for_farmer(db, farmer)
                msg = t(
                    "fruits_found",
                    lang,
                    name=farmer.name,
                    village=farmer.village,
                    taluk=farmer.taluk,
                    land_acres=hydrated.land_acres,
                )
                db.commit()
                return _menu_response(farmer, msg)
            ctx["step"] = "name"
            farmer.dialogue_state = "PROFILE"
            farmer.dialogue_context_json = json.dumps(ctx)
            db.commit()
            return {"text": t("ask_name", lang), "buttons": [], "state": "PROFILE", "language": lang}
        return {"text": t("otp_invalid", lang), "buttons": ["1234"], "state": "OTP", "language": lang}

    if state == "PROFILE":
        step = ctx.get("step", "name")
        if step == "name":
            ctx["name"] = raw or "Farmer"
            ctx["step"] = "taluk"
            farmer.dialogue_context_json = json.dumps(ctx)
            db.commit()
            taluk_btns = ["ಮಂಡ್ಯ", "ಹಾಸನ", "ತುಮಕೂರು"] if lang == "kn" else ["Mandya", "Hassan", "Tumakuru"]
            return {"text": t("ask_taluk", lang), "buttons": taluk_btns, "state": "PROFILE", "language": lang}
        if step == "taluk":
            ctx["taluk"] = normalize_taluk(raw)
            ctx["district"] = ctx["taluk"]
            ctx["step"] = "village"
            farmer.dialogue_context_json = json.dumps(ctx)
            db.commit()
            return {"text": t("ask_village", lang), "buttons": [], "state": "PROFILE", "language": lang}
        if step == "village":
            ctx["village"] = raw or "Kiragavalu"
            ctx["hobli"] = ctx["village"]
            ctx["step"] = "land_acres"
            farmer.dialogue_context_json = json.dumps(ctx)
            db.commit()
            return {"text": t("ask_land", lang), "buttons": ["1.5", "2.0", "3.0"], "state": "PROFILE", "language": lang}
        if step == "land_acres":
            try:
                ctx["land_acres"] = float("".join(c for c in norm if c.isdigit() or c == ".") or "2.0")
            except ValueError:
                ctx["land_acres"] = 2.0
            ctx["step"] = "crops"
            farmer.dialogue_context_json = json.dumps(ctx)
            db.commit()
            crop_btns = ["ಭತ್ತ", "ರಾಗಿ", "ಮೆಕ್ಕೆಜೋಳ", "ಶೇಂಗಾ"] if lang == "kn" else ["paddy", "ragi", "maize", "groundnut"]
            return {"text": t("ask_crops", lang), "buttons": crop_btns, "state": "PROFILE", "language": lang}
        if step == "crops":
            ctx["crops"] = normalize_crops(raw)
            ctx["step"] = "irrigation"
            farmer.dialogue_context_json = json.dumps(ctx)
            db.commit()
            irr_btns = ["ಮಳೆಯಾಶ್ರಿತ", "ನೀರಾವರಿ"] if lang == "kn" else ["rainfed", "irrigated"]
            return {"text": t("ask_irrigation", lang), "buttons": irr_btns, "state": "PROFILE", "language": lang}
        if step == "irrigation":
            ctx["irrigation"] = normalize_irrigation(raw)
            ctx["step"] = "has_bank_account"
            farmer.dialogue_context_json = json.dumps(ctx)
            db.commit()
            return {"text": t("ask_bank", lang), "buttons": [t("yes", lang), t("no", lang)], "state": "PROFILE", "language": lang}
        if step == "has_bank_account":
            has_bank = lower in ("yes", "y", "ಹೌದು", "true", "1") or "ಹೌದು" in raw
            upsert_profile_fields(
                db,
                farmer,
                {
                    "name": ctx.get("name", "Farmer"),
                    "taluk": ctx.get("taluk", "Mandya"),
                    "district": ctx.get("district", "Mandya"),
                    "village": ctx.get("village", "Kiragavalu"),
                    "hobli": ctx.get("hobli", "Kiragavalu"),
                    "land_acres": ctx.get("land_acres", 2.0),
                    "crops": ctx.get("crops", ["paddy"]),
                    "irrigation": ctx.get("irrigation", "rainfed"),
                    "has_bank_account": has_bank,
                    "age": 38,
                    "is_govt_employee": False,
                    "has_enterprise": False,
                },
                source="self_declared",
                trust_level=1,
            )
            farmer.dialogue_context_json = "{}"
            res = _format_schemes_reply(db, farmer)
            res["text"] = f"{t('profile_saved', lang)}\n{res['text']}"[:300]
            db.commit()
            return res

    if lower in ("menu", "ಮೆನು", "back"):
        db.commit()
        return _menu_response(farmer)

    if state == "SCHEME_DETAIL":
        detail = _format_single_scheme(db, farmer, raw)
        if detail:
            db.commit()
            return detail

    if (
        raw in ("ನನ್ನ ಯೋಜನೆಗಳು", "1")
        or norm == "1"
        or "my scheme" in lower
        or "ನನ್ನ ಯೋಜನೆ" in raw
        or "ಯಾವ ಯೋಜನೆ" in raw
        or "ಯೋಜನೆ ತೋರಿಸಿ" in raw
        or "ಯೋಜನೆ ಸಿಗುತ್ತದೆ" in raw
        or "ಅರ್ಹತೆ" in raw
    ):
        res = _format_schemes_reply(db, farmer)
        db.commit()
        return res

    if raw in ("ಪ್ರಶ್ನೆ ಕೇಳಿ", "2") or norm == "2" or lower in ("ask", "ask a question"):
        farmer.dialogue_state = "ASK"
        db.commit()
        return {"text": t("ask_prompt", lang), "buttons": ["Menu" if lang == "en" else "ಮೆನು"], "state": "ASK", "language": lang}

    if raw in ("ಹತ್ತಿರದ ಬೀಜ ಕೇಂದ್ರ", "3") or norm == "3" or "seed" in lower or "outlet" in lower or "ಬೀಜ" in raw or "ಗೊಬ್ಬರ" in raw:
        outlets = find_nearest_outlets(taluk=farmer.taluk)
        lines = [f"{o['name']} ({o['distance_km']} km): {o['items']}" for o in outlets]
        return _menu_response(farmer, "\n".join(lines))

    if raw in ("ಅಧಿಕಾರಿಯೊಂದಿಗೆ ಮಾತನಾಡಿ", "4") or norm == "4" or "officer" in lower or "ಅಧಿಕಾರಿ" in raw:
        case = _create_handoff_case(db, farmer, raw)
        return _menu_response(farmer, t("handoff_created", lang, case_id=case.id))

    if "weather" in lower or "ಹವಾಮಾನ" in raw or "ಮಳೆ ಬರುತ್ತ" in raw or "ಮಳೆ ಇದೆಯೇ" in raw:
        w = get_weather_alert(farmer.taluk or "Mandya", lang=lang)
        return _menu_response(farmer, w["message"])

    if "price" in lower or "mandi" in lower or "ಬೆಲೆ" in raw or "ಮಾರುಕಟ್ಟೆ" in raw or "ರೇಟ್" in raw:
        prices = get_market_prices(lang=lang)
        lines = [f"{p['crop'].title()} ({p['market']}): {p['modal_price']} {p['unit']}" for p in prices[:3]]
        return _menu_response(farmer, "\n".join(lines))

    if "harvest" in lower or "ಕಟಾವು" in raw:
        plan = get_harvest_plan("paddy", lang=lang)
        lines = [f"{s['estimated_date']}: {s['stage']}" for s in plan["stages"]]
        return _menu_response(farmer, "\n".join(lines))

    if any("\u0c80" <= ch <= "\u0cff" for ch in raw):
        lang = "kn"
        farmer.language = "kn"

    qa = answer_question(raw, lang=lang)
    if qa["handoff"] or not qa["answered"]:
        case = _create_handoff_case(db, farmer, raw)
        msg = f"{t('low_confidence', lang)} {t('handoff_created', lang, case_id=case.id)}"
        return {"text": msg[:300], "buttons": t("menu_buttons", lang), "state": "HELP_OFFICER", "language": lang, "handoff_case_id": case.id}

    return {
        "text": qa["answer"][:300],
        "buttons": t("menu_buttons", lang),
        "state": "ASK",
        "language": lang,
        "citations": qa["citations"],
        "confidence": qa["confidence"],
    }
