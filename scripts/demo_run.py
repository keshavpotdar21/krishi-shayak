import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from fastapi.testclient import TestClient
from backend.app.main import app
from scripts.seed import run_seed


def run_demo() -> None:
    print("1. Seeding 50 synthetic farmers across 3 taluks...")
    print(run_seed(reset=True))

    with TestClient(app) as client:
        phone = "9888887777"
        print("2. Registering a new farmer in Kannada...")
        for msg in ["hi", "ಕನ್ನಡ", "ಹೌದು", "1234", "Suresh", "Mandya", "Kiragavalu", "2.0", "paddy, ragi", "rainfed", "ಹೌದು"]:
            resp = client.post("/api/channel/message", json={"phone": phone, "text": msg}).json()
        print("   Registration complete. Ranked matches:", len(resp.get("matches", [])))

        print("3. Sending Kannada voice note question...")
        voice_resp = client.post(
            "/api/channel/audio",
            data={"phone": phone, "lang_hint": "kn", "transcript_hint": "ಪಿಎಂ ಕಿಸಾನ್ ಯೋಜನೆಗೆ ಯಾವ ದಾಖಲೆಗಳು ಬೇಕು?"},
        ).json()
        print("   Voice reply:", voice_resp["text"])
        print("   TTS audio bytes (b64 len):", len(voice_resp["audio_base64"]))

        print("4. Running simulated toll-free call...")
        call_start = client.post("/api/call/inbound", json={"phone": phone, "lang": "kn"}).json()
        client.post(f"/api/call/{call_start['session_id']}/turn", json={"input": "1"})
        call_schemes = client.post(f"/api/call/{call_start['session_id']}/turn", json={"input": "1234"}).json()
        print("   Call AI read:", call_schemes["reply"])

        print("5. Officer approves content, generates 9:16 MP4 video, and runs broadcast fallback...")
        content_list = client.get("/api/officer/content").json()["items"]
        draft_id = next(c["id"] for c in content_list if c["status"] == "draft")
        client.post(f"/api/officer/content/{draft_id}/approve", json={"approved": True, "officer_name": "officer"})
        vid = client.post(f"/api/officer/content/{draft_id}/video").json()
        print("   Generated MP4:", vid["media_path"])

        bcast = client.post("/api/officer/broadcast", json={"scheme_id": "pm-kisan"}).json()
        adv = client.post("/api/officer/broadcast/advance?force=true").json()
        print("   Broadcast:", bcast, "Fallback advanced count:", len(adv["updated"]))

        cov = client.get("/api/officer/coverage").json()["totals"]
        print("6. Coverage totals:", json.dumps(cov))


if __name__ == "__main__":
    run_demo()
