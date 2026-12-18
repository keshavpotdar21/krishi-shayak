import csv
import json
import math
from datetime import datetime, timedelta
from typing import Any
from sqlalchemy.orm import Session
from backend.app.config import settings
from backend.app.db.models import ApplicationRecord


def get_weather_alert(taluk: str, lang: str = "kn") -> dict[str, Any]:
    path = settings.synthetic_dir / "weather.json"
    if not path.exists():
        return {"taluk": taluk, "message": "Weather data unavailable"}
    data = json.loads(path.read_text(encoding="utf-8"))
    key = next((k for k in data if k.lower() == (taluk or "").strip().lower()), "Mandya")
    entry = data[key]
    if lang == "kn":
        msg = f"{key} ಹವಾಮಾನ: {entry['forecast_kn']} ಸಲಹೆ: {entry['advisory_kn']}"
    else:
        msg = f"{key} weather: {entry['forecast_en']} Advice: {entry['advisory_en']}"
    return {"taluk": key, "message": msg, "raw": entry}


def get_market_prices(crop: str = "", market: str = "", lang: str = "kn") -> list[dict[str, Any]]:
    path = settings.synthetic_dir / "prices.csv"
    rows: list[dict[str, Any]] = []
    if not path.exists():
        return rows
    with path.open("r", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            if crop and crop.strip().lower() not in row["crop"].lower():
                continue
            if market and market.strip().lower() not in row["market"].lower():
                continue
            rows.append(row)
    return rows


def get_harvest_plan(crop: str, sowing_date_str: str = "", lang: str = "kn") -> dict[str, Any]:
    stages_en = ["Land preparation & sowing", "Vegetative growth & weeding", "Flowering & grain filling", "Harvesting & safe drying"]
    stages_kn = ["ಭೂಮಿ ಸಿದ್ಧತೆ ಮತ್ತು ಬಿತ್ತನೆ", "ಬೆಳವಣಿಗೆ ಮತ್ತು ಕಳೆ ನಿರ್ವಹಣೆ", "ಹೂವು ಮತ್ತು ಕಾಳು ಕಟ್ಟುವ ಹಂತ", "ಕಟಾವು ಮತ್ತು ಸುರಕ್ಷಿತ ಒಣಗಿಸುವಿಕೆ"]
    try:
        base_date = datetime.strptime(sowing_date_str, "%Y-%m-%d").date() if sowing_date_str else datetime.utcnow().date()
    except ValueError:
        base_date = datetime.utcnow().date()
    offsets = [0, 25, 60, 95]
    items = []
    labels = stages_kn if lang == "kn" else stages_en
    for lbl, days in zip(labels, offsets):
        items.append({"stage": lbl, "estimated_date": (base_date + timedelta(days=days)).isoformat()})
    return {"crop": crop or "paddy", "stages": items}


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lon = math.radians(lon2 - lon1)
    a = math.sin(d_lat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(d_lon / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(a)), 2)


def find_nearest_outlets(taluk: str = "", lat: float | None = None, lon: float | None = None) -> list[dict[str, Any]]:
    path = settings.synthetic_dir / "outlets.csv"
    if not path.exists():
        return []
    taluk_coords = {
        "mandya": (12.5218, 76.8951),
        "hassan": (13.0072, 76.0962),
        "tumakuru": (13.3392, 77.1140),
    }
    if lat is None or lon is None:
        lat, lon = taluk_coords.get((taluk or "mandya").strip().lower(), (12.5218, 76.8951))
    outlets: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            o_lat = float(row["lat"])
            o_lon = float(row["lon"])
            dist = _haversine_km(lat, lon, o_lat, o_lon)
            outlets.append(
                {
                    "id": row["id"],
                    "name": row["name"],
                    "taluk": row["taluk"],
                    "address": row["address"],
                    "items": row["items"],
                    "distance_km": dist,
                    "map_url": f"https://maps.google.com/?q={o_lat},{o_lon}",
                }
            )
    outlets.sort(key=lambda x: x["distance_km"])
    return outlets[:3]


def upsert_application_status(db: Session, farmer_id: int, scheme_id: str, status: str) -> ApplicationRecord:
    rec = (
        db.query(ApplicationRecord)
        .filter(ApplicationRecord.farmer_id == farmer_id, ApplicationRecord.scheme_id == scheme_id)
        .first()
    )
    if rec:
        rec.status = status
    else:
        rec = ApplicationRecord(farmer_id=farmer_id, scheme_id=scheme_id, status=status)
        db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec
