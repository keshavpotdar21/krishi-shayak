import json
from pathlib import Path
from typing import Any

_BASE = Path(__file__).resolve().parent
_STRINGS: dict[str, dict[str, Any]] = {}


def _load() -> None:
    if _STRINGS:
        return
    for lang in ("kn", "en"):
        with (_BASE / f"{lang}.json").open("r", encoding="utf-8") as handle:
            _STRINGS[lang] = json.load(handle)


def t(key: str, lang: str = "kn", **kwargs: Any) -> Any:
    _load()
    catalog = _STRINGS.get(lang) or _STRINGS["kn"]
    val = catalog.get(key, _STRINGS["en"].get(key, key))
    if isinstance(val, str) and kwargs:
        return val.format(**kwargs)
    return val


def all_keys(lang: str) -> set[str]:
    _load()
    return set(_STRINGS.get(lang, {}).keys())
