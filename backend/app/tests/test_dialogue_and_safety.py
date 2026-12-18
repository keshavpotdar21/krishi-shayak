from fastapi.testclient import TestClient
from backend.app.core.i18n import all_keys
from backend.app.core.trainer import get_trainer
from backend.app.main import app
from scripts.seed import run_seed


def test_i18n_key_parity():
    assert all_keys("kn") == all_keys("en")


def test_registration_consent_stop_and_safety():
    run_seed(reset=True)
    with TestClient(app) as client:
        phone = "9777776666"
        r0 = client.post("/api/channel/message", json={"phone": phone, "text": "hi"}).json()
        assert r0["state"] == "LANGUAGE"

        r1 = client.post("/api/channel/message", json={"phone": phone, "text": "English"}).json()
        assert r1["state"] == "CONSENT"

        r_declined = client.post("/api/channel/message", json={"phone": phone, "text": "No"}).json()
        assert r_declined["state"] == "LANGUAGE"

        client.post("/api/channel/message", json={"phone": phone, "text": "ಕನ್ನಡ"})
        r_yes = client.post("/api/channel/message", json={"phone": phone, "text": "ಹೌದು"}).json()
        assert r_yes["state"] == "OTP"

        for msg in ["1234", "Kiran", "Mandya", "Dudda", "2.0", "paddy", "rainfed", "ಹೌದು"]:
            r_step = client.post("/api/channel/message", json={"phone": phone, "text": msg}).json()
        assert len(r_step["matches"]) >= 4

        r_refuse = client.post("/api/channel/message", json={"phone": phone, "text": "How many rupees exact amount do I get?"}).json()
        assert "official" in r_refuse["text"].lower() or "ಅಧಿಕೃತ" in r_refuse["text"]

        r_cite = client.post("/api/channel/message", json={"phone": phone, "text": "ಪಿಎಂ ಕಿಸಾನ್ ಯೋಜನೆಗೆ ಯಾವ ದಾಖಲೆಗಳು ಬೇಕು?"}).json()
        assert r_cite["citations"]

        r_handoff = client.post("/api/channel/message", json={"phone": phone, "text": "zxqvbnm quantum tractor astrophysics"}).json()
        assert r_handoff["handoff_case_id"] is not None

        r_stop = client.post("/api/channel/message", json={"phone": phone, "text": "STOP"}).json()
        assert "opted out" in r_stop["text"].lower() or "ತೆಗೆದುಹಾಕಲಾಗಿದೆ" in r_stop["text"]


def test_bilingual_llm_trainer():
    trainer = get_trainer()
    metrics = trainer.train()
    assert metrics["samples"] >= 16
    assert metrics["accuracy"] >= 0.85
    pred_kn = trainer.predict("ಪಿಎಂ ಕಿಸಾನ್ ದಾಖಲೆಗಳು", lang="kn")
    assert pred_kn["matched"] is True
    pred_en = trainer.predict("Documents needed for PM-KISAN", lang="en")
    assert pred_en["matched"] is True


def test_farmer_self_registration_login_and_kannada_voice():
    run_seed(reset=True)
    with TestClient(app) as client:
        reg = client.post(
            "/api/farmers/register",
            json={
                "phone": "9845098450",
                "language": "kn",
                "name": "ಮಂಜುನಾಥ್",
                "taluk": "ಮಂಡ್ಯ",
                "village": "ಕಿರಗಾವಲು",
                "land_acres": 2.5,
                "crops": ["ಭತ್ತ", "ರಾಗಿ"],
                "irrigation": "ಮಳೆಯಾಶ್ರಿತ",
                "has_bank_account": True,
                "has_enterprise": False,
                "consent": True,
            },
        )
        assert reg.status_code == 200
        data = reg.json()
        assert data["language"] == "kn"
        assert len(data["matches"]) >= 4
        assert data["profile"]["crops"] == ["paddy", "ragi"]
        assert len(data["audio_base64"]) > 1000

        login = client.post("/api/farmers/login", json={"phone": "9845098450", "language": "kn"})
        assert login.status_code == 200
        assert login.json()["profile"]["name"] == "ಮಂಜುನಾಥ್"

        chat = client.post("/api/channel/message", json={"phone": "9845098450", "text": "ನನ್ನ ಯೋಜನೆಗಳು", "include_audio": True})
        assert chat.status_code == 200
        assert len(chat.json()["matches"]) >= 4
        assert len(chat.json()["audio_base64"]) > 1000

        q_loan = client.post("/api/channel/message", json={"phone": "9845098450", "text": "ರೈತರಿಗೆ ಬೆಳೆ ಸಾಲ ಯಾವ ಬ್ಯಾಂಕ್ ನಲ್ಲಿ ಸಿಗುತ್ತದೆ"}).json()
        assert q_loan["citations"]
        q_pond = client.post("/api/channel/message", json={"phone": "9845098450", "text": "ಮಳೆಯಾಶ್ರಿತ ಜಮೀನಿಗೆ ಕೃಷಿ ಹೊಂಡ ಸಹಾಯಧನ"}).json()
        assert q_pond["citations"]
        q_mixed = client.post("/api/channel/message", json={"phone": "9845098450", "text": "PM Kisan ಗೆ ಏನು documents ಬೇಕು"}).json()
        assert q_mixed["citations"]
