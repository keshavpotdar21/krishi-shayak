import json
from typing import Any
from backend.app.config import settings
from backend.app.providers.llm import get_llm_provider

_EXPLANATION_CACHE: dict[str, str] = {}


def _template_explain(match: dict[str, Any], lang: str) -> str:
    status = match["status"]
    name = match["name_kn"] if lang == "kn" else match["name_en"]
    met = ", ".join(match["reasons_met"][:2]) or "-"
    step = match.get("one_step_away") or (", ".join(match["reasons_failed"][:2]) or "-")
    verify_note_kn = "ಇದು ಮಾದರಿ ಮಾಹಿತಿ, ಅಧಿಕೃತ ಮೂಲದಿಂದ ದೃಢೀಕರಿಸಿ."
    verify_note_en = "Illustrative details; please confirm with official source."

    if lang == "kn":
        if status == "eligible":
            body = f"{name}: ನೀವು ಅರ್ಹರಾಗಿದ್ದೀರಿ ({met}). ಅಗತ್ಯ ದಾಖಲೆಗಳೊಂದಿಗೆ ರೈತ ಸಂಪರ್ಕ ಕೇಂದ್ರಕ್ಕೆ ಭೇಟಿ ನೀಡಿ."
        elif status == "maybe":
            body = f"{name}: ನಿಮ್ಮ ಸ್ವಯಂ ಘೋಷಿತ ಮಾಹಿತಿಯಂತೆ ನೀವು ಅರ್ಹರಾಗಿರಬಹುದು ({met}). ದೃಢೀಕರಣಕ್ಕಾಗಿ ದಾಖಲೆಗಳನ್ನು ತೋರಿಸಿ."
        elif status == "near_miss":
            body = f"{name}: ನೀವು ಒಂದು ಹೆಜ್ಜೆ ದೂರದಲ್ಲಿದ್ದೀರಿ - {step}. ಇದನ್ನು ಪೂರ್ಣಗೊಳಿಸಿದರೆ ಅರ್ಹತೆ ಸಿಗಬಹುದು."
        else:
            body = f"{name}: ಸದ್ಯಕ್ಕೆ ಅರ್ಹತೆ ಕಂಡುಬಂದಿಲ್ಲ ({step})."
        return f"{body} {verify_note_kn}" if match.get("verify") else body

    if status == "eligible":
        body = f"{name}: You qualify based on {met}. Keep your checklist ready and apply at your nearest centre."
    elif status == "maybe":
        body = f"{name}: You may be eligible based on self-declared details ({met}). Official document check is needed."
    elif status == "near_miss":
        body = f"{name}: You are one step away - {step}. Completing this item can make you eligible."
    else:
        body = f"{name}: Currently not eligible because {step}."
    return f"{body} {verify_note_en}" if match.get("verify") else body


def explain_match(match: dict[str, Any], lang: str = "kn") -> str:
    cache_key = json.dumps(
        {
            "id": match["scheme_id"],
            "status": match["status"],
            "met": match["reasons_met"],
            "failed": match["reasons_failed"],
            "lang": lang,
        },
        sort_keys=True,
    )
    if cache_key in _EXPLANATION_CACHE:
        return _EXPLANATION_CACHE[cache_key]

    if settings.llm_provider.lower() == "hosted" and settings.llm_api_key:
        system_prompt = (
            f"Explain this result in 3 short sentences at a Class 5 reading level, in {lang}. "
            "Use only the facts given. Do not add amounts, dates or rules."
        )
        user_prompt = json.dumps(
            {
                "scheme": match["name_kn"] if lang == "kn" else match["name_en"],
                "status": match["status"],
                "reasons_met": match["reasons_met"],
                "reasons_failed": match["reasons_failed"],
                "one_step_away": match.get("one_step_away", ""),
                "verify": match.get("verify", True),
            },
            ensure_ascii=False,
        )
        generated = get_llm_provider().generate(system_prompt, user_prompt, max_tokens=200)
        if generated:
            _EXPLANATION_CACHE[cache_key] = generated
            return generated

    fallback = _template_explain(match, lang)
    _EXPLANATION_CACHE[cache_key] = fallback
    return fallback
