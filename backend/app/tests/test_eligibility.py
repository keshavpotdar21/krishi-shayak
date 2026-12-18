from backend.app.core.eligibility import evaluate_all_schemes, evaluate_scheme, load_scheme_yamls


def test_operators_coverage():
    scheme = {
        "id": "op-test",
        "name_en": "Op Test",
        "name_kn": "Op Test KN",
        "verify": True,
        "rules": {
            "all": [
                {"field": "land_acres", "op": ">", "value": 0, "label_en": "Has land"},
                {"field": "age", "op": ">=", "value": 18, "label_en": "Adult"},
                {"field": "age", "op": "<=", "value": 70, "label_en": "Max age"},
                {"field": "land_acres", "op": "<", "value": 100, "label_en": "Smallholder"},
                {"field": "has_bank_account", "op": "==", "value": True, "label_en": "Bank"},
                {"field": "category", "op": "!=", "value": "NONE", "label_en": "Category"},
                {"field": "taluk", "op": "in", "value": ["Mandya", "Hassan"], "label_en": "Pilot taluk"},
            ],
            "any": [
                {"field": "crops", "op": "intersects", "value": ["paddy", "ragi"], "label_en": "Covered crop"}
            ],
            "none": [
                {"field": "is_govt_employee", "op": "==", "value": True, "label_en": "Not govt employee"}
            ],
        },
        "documents": ["RTC"],
        "apply_steps_en": ["Visit RSK"],
    }
    profile = {
        "land_acres": 2.0,
        "age": 35,
        "has_bank_account": True,
        "category": "OBC",
        "taluk": "Mandya",
        "crops": ["ragi"],
        "is_govt_employee": False,
        "trust_levels": {
            "land_acres": 2,
            "age": 2,
            "has_bank_account": 2,
            "category": 2,
            "taluk": 2,
            "crops": 2,
            "is_govt_employee": 2,
        },
    }
    res = evaluate_scheme(profile, scheme, lang="en")
    assert res["status"] == "eligible"
    assert len(res["reasons_failed"]) == 0


def test_statuses_ten_synthetic_farmers_per_scheme():
    schemes = load_scheme_yamls()
    assert len(schemes) >= 5

    synthetic_farmers = [
        {"land_acres": 2.5, "crops": ["paddy"], "age": 40, "irrigation": "rainfed", "has_bank_account": True, "has_enterprise": True, "is_govt_employee": False, "trust_levels": {k: 2 for k in ("land_acres", "crops", "age", "irrigation", "has_bank_account", "has_enterprise", "is_govt_employee")}},
        {"land_acres": 2.5, "crops": ["paddy"], "age": 40, "irrigation": "rainfed", "has_bank_account": True, "has_enterprise": False, "is_govt_employee": False, "trust_levels": {k: 1 for k in ("land_acres", "crops", "age", "irrigation", "has_bank_account", "has_enterprise", "is_govt_employee")}},
        {"land_acres": 2.0, "crops": ["maize"], "age": 30, "irrigation": "rainfed", "has_bank_account": False, "has_enterprise": False, "is_govt_employee": False, "trust_levels": {k: 2 for k in ("land_acres", "crops", "age", "irrigation", "has_bank_account", "has_enterprise", "is_govt_employee")}},
        {"land_acres": 0.0, "crops": [], "age": 16, "irrigation": "irrigated", "has_bank_account": False, "has_enterprise": False, "is_govt_employee": True, "trust_levels": {k: 2 for k in ("land_acres", "crops", "age", "irrigation", "has_bank_account", "has_enterprise", "is_govt_employee")}},
        {"land_acres": 1.2, "crops": ["ragi", "tur"], "age": 55, "irrigation": "irrigated", "has_bank_account": True, "has_enterprise": False, "is_govt_employee": False, "trust_levels": {k: 2 for k in ("land_acres", "crops", "age", "irrigation", "has_bank_account", "has_enterprise", "is_govt_employee")}},
        {"land_acres": 0.5, "crops": ["groundnut"], "age": 24, "irrigation": "rainfed", "has_bank_account": True, "has_enterprise": True, "is_govt_employee": False, "trust_levels": {k: 2 for k in ("land_acres", "crops", "age", "irrigation", "has_bank_account", "has_enterprise", "is_govt_employee")}},
        {"land_acres": 3.0, "crops": ["potato"], "age": 45, "irrigation": "rainfed", "has_bank_account": True, "has_enterprise": False, "is_govt_employee": False, "trust_levels": {k: 2 for k in ("land_acres", "crops", "age", "irrigation", "has_bank_account", "has_enterprise", "is_govt_employee")}},
        {"land_acres": 1.8, "crops": ["cotton"], "age": 17, "irrigation": "irrigated", "has_bank_account": True, "has_enterprise": True, "is_govt_employee": False, "trust_levels": {k: 1 for k in ("land_acres", "crops", "age", "irrigation", "has_bank_account", "has_enterprise", "is_govt_employee")}},
        {"land_acres": None, "crops": ["paddy"], "age": 38, "irrigation": "rainfed", "has_bank_account": True, "has_enterprise": False, "is_govt_employee": False, "trust_levels": {k: 2 for k in ("land_acres", "crops", "age", "irrigation", "has_bank_account", "has_enterprise", "is_govt_employee")}},
        {"land_acres": 4.0, "crops": ["paddy", "maize"], "age": 50, "irrigation": "rainfed", "has_bank_account": True, "has_enterprise": False, "is_govt_employee": True, "trust_levels": {k: 2 for k in ("land_acres", "crops", "age", "irrigation", "has_bank_account", "has_enterprise", "is_govt_employee")}},
    ]

    for scheme in schemes:
        statuses_seen = set()
        for prof in synthetic_farmers:
            res = evaluate_scheme(prof, scheme, lang="en")
            statuses_seen.add(res["status"])
            assert res["documents"]
            assert res["apply_steps"]
            if res["status"] == "near_miss":
                assert res["one_step_away"] != ""
        assert len(statuses_seen) >= 3

    ranked = evaluate_all_schemes(synthetic_farmers[0], schemes, lang="kn")
    assert ranked[0]["status"] == "eligible"
    assert ranked[0]["bundles"]
