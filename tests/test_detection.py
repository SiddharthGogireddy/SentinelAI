import fitz
import pytest
import requests
from fastapi.testclient import TestClient

from backend.annotation.label_suggester import suggest_labels
from backend.app import app
from backend.risk.risk_levels import RISK_DATABASE
from backend.services.access_rules import ACCESS_RULES
from backend.services.detector import load_cutoffs
from backend.services.pdf_highlighter import highlight_pdf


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
    assert set(RISK_DATABASE) == set(load_cutoffs()) | set(ACCESS_RULES)
    assert len(RISK_DATABASE) == 10


def test_analyze_endpoint():
    response = TestClient(app).post(
        "/api/analyze", json={"text": "We may access your camera."}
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


@pytest.mark.parametrize("error, status, message", [
    (requests.ConnectionError, 503, "isn't running"),
    (requests.ReadTimeout, 504, "too long"),
    (requests.HTTPError, 502, "model is installed"),
])
def test_explain_reports_ollama_problems(monkeypatch, error, status, message):
    def fail(*args, **kwargs):
        raise error

    monkeypatch.setattr("requests.post", fail)
    response = TestClient(app).post(
        "/api/explain", json={"clause": "x", "labels": ["camera"]}
    )
    assert response.status_code == status
    assert message in response.json()["detail"]


def test_pdf_highlights_only_risks_in_the_most_serious_color(tmp_path):
    texts = ["Cookies and camera.", "Nothing here.", "Only cookies."]
    document = fitz.open()
    page = document.new_page()
    for i, text in enumerate(texts):
        page.insert_text((50, 50 + 40 * i), text)
    document.save(tmp_path / "in.pdf")

    levels = [["Low", "High"], [], ["Low"]]
    highlight_pdf(tmp_path / "in.pdf", tmp_path / "out.pdf", [
        {"clause": text, "page": 1, "alerts": [{"level": x} for x in level]}
        for text, level in zip(texts, levels)
    ])

    page = fitz.open(tmp_path / "out.pdf")[0]
    marked = [
        (page.get_textbox(a.rect).strip(), a.colors["stroke"]) for a in page.annots()
    ]
    assert [text for text, _ in marked] == [texts[0], texts[2]]
    assert marked[0][1] == pytest.approx((1, 0.75, 0.75))    # light red
    assert marked[1][1] == pytest.approx((0.75, 0.95, 0.75))  # light green
