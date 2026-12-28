import pytest
from fastapi.testclient import TestClient

from backend.annotation.label_suggester import RULES, suggest_labels
from backend.app import app
from backend.risk.risk_levels import RISK_DATABASE


@pytest.mark.parametrize("clause, expected", [
    ("We may access your camera.", ["camera"]),
    ("We do not access your camera.", []),
    ("We don\u2019t collect GPS data.", []),
    ("We will never read your clipboard.", []),
    ("We do not use your camera without your consent.", ["camera"]),
    ("We do not sell data, but we use your location.", ["location"]),
    ("We do not only use cookies.", ["cookies"]),
    ("If you do not allow location access, some features stop.", ["location"]),
    ("Choose allocation settings for your account.", []),
])
def test_labels(clause, expected):
    assert suggest_labels(clause) == expected


def test_every_label_has_an_alert():
    assert set(RULES) <= set(RISK_DATABASE)


def test_analyze_endpoint():
    response = TestClient(app).post(
        "/api/analyze", json={"text": "We may access your clipboard."}
    )
    assert response.json()["data"]["summary"]["high"] == 1


def test_explain_endpoint(monkeypatch):
    class Fake:
        def raise_for_status(self): pass
        def json(self): return {"response": " ok "}

    monkeypatch.setattr("requests.post", lambda *a, **k: Fake())
    response = TestClient(app).post(
        "/api/explain", json={"clause": "x", "labels": ["camera"]}
    )
    assert response.json()["explanation"] == "ok"
