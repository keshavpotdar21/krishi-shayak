import base64
from pathlib import Path
from fastapi.testclient import TestClient
from backend.app.main import app
from scripts.seed import run_seed


def test_voice_note_and_call_and_fallback_and_video():
    run_seed(reset=True)
    with TestClient(app) as client:
        v_kn = client.post(
            "/api/channel/audio",
            data={"phone": "9000000001", "lang_hint": "kn", "transcript_hint": "ಕೃಷಿ ಭಾಗ್ಯ ಹೊಂಡ ಯೋಜನೆ ಮಾಹಿತಿ ನೀಡಿ"},
        ).json()
        assert v_kn["transcript"]["language"] == "kn"
        wav_bytes = base64.b64decode(v_kn["audio_base64"])
        assert wav_bytes[:4] == b"RIFF"

        c_in = client.post("/api/call/inbound", json={"phone": "9000000001", "lang": "kn"}).json()
        sid = c_in["session_id"]
        client.post(f"/api/call/{sid}/turn", json={"input": "1"})
        c_schemes = client.post(f"/api/call/{sid}/turn", json={"input": "1234"}).json()
        assert "1" in c_schemes["reply"]

        c_no_consent = client.post("/api/call/outbound", json={"phone": "9000000050", "lang": "kn"})
        assert c_no_consent.status_code == 400

        bcast = client.post("/api/officer/broadcast", json={"scheme_id": "pm-kisan"}).json()
        assert bcast["jobs_created"] > 0

        adv1 = client.post("/api/officer/broadcast/advance?force=true").json()
        assert any(u["step"] == "sms" for u in adv1["updated"])
        adv2 = client.post("/api/officer/broadcast/advance?force=true").json()
        assert any(u["step"] == "ai_call" for u in adv2["updated"])
        adv3 = client.post("/api/officer/broadcast/advance?force=true").json()
        assert any(u["step"] == "officer_task" for u in adv3["updated"])

        content = client.get("/api/officer/content").json()["items"]
        approved = next(i for i in content if i["status"] == "approved")
        vid = client.post(f"/api/officer/content/{approved['id']}/video").json()
        mp4_name = Path(vid["media_path"]).name
        mp4_path = Path("data/media") / mp4_name
        assert mp4_path.exists()
        assert 0 < mp4_path.stat().st_size < 16 * 1024 * 1024
