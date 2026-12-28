import json
import pickle
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from backend.annotation.label_suggester import RULES, suggest_labels
from backend.app import app
from backend.services import detector
from backend.services.access_rules import ACCESS_RULES
from backend.services.detector import SHARING_NOTE, detect, load_cutoffs, load_model

CLAUSE = (
    "This page explains our practices. We share data with partners. "
    "We may use your camera."
)
OLD_ALERT_FIELDS = {"level", "title", "message", "recommendation", "evidence"}


class FakeModel:
    """Gives `label` a score of 0.9 in any text that contains `word`."""

    def __init__(self, label="third_party_sharing", word="share data"):
        self.label, self.word = label, word

    def predict_proba(self, texts):
        import numpy as np

        return np.array([
            [0.9 if name == self.label and self.word in text else 0.1
             for name in load_cutoffs()]
            for text in texts
        ])


@pytest.fixture
def model_path(monkeypatch, tmp_path):
    path = tmp_path / "tfidf.pkl"
    monkeypatch.setattr(detector, "MODEL_PATH", path)
    load_model.cache_clear()
    yield path
    load_model.cache_clear()


@pytest.fixture
def fake_model(model_path):
    model_path.write_bytes(pickle.dumps(FakeModel()))


def analyze(text):
    response = TestClient(app).post("/api/analyze", json={"text": text})
    assert response.status_code == 200
    return response.json()["data"]


def test_model_covers_six_labels_and_rules_the_other_four():
    assert len(load_cutoffs()) == 6
    assert set(ACCESS_RULES) == {"camera", "microphone", "contacts", "photos"}


def test_model_and_rule_findings(fake_model):
    data = analyze(CLAUSE)
    camera, sharing = data["results"][0]["alerts"]

    assert data["detector"] == {
        "mode": "model_and_rules", "reason": None, "message": None,
    }
    assert data["results"][0]["labels"] == ["camera", "third_party_sharing"]
    assert (camera["detected_by"], camera["keyword"], camera["score"]) == (
        "rule", "camera", None)
    assert camera["highlight"] == "We may use your camera."
    assert (sharing["detected_by"], sharing["keyword"], sharing["score"]) == (
        "model", None, 0.9)
    assert sharing["highlight"] == "We share data with partners."
    assert camera["evidence"] == sharing["evidence"] == CLAUSE


def test_rules_do_not_add_labels_the_model_rejected(fake_model):
    assert suggest_labels("We use cookies.") == ["cookies"]
    assert detect(["We use cookies."]) == [[]]


def test_sentences_do_not_change_what_is_flagged(model_path):
    class OnlySentences(FakeModel):
        def predict_proba(self, texts):
            scores = super().predict_proba(texts)
            scores[[len(t) > 40 for t in texts]] = 0.1
            return scores

    detector.load_model.cache_clear()
    assert detector.model_findings(OnlySentences(), [CLAUSE]) == [[]]


@pytest.mark.parametrize("content, reason", [
    (None, "missing"), (b"not a model", "unreadable"),
])
def test_without_a_usable_model_rules_do_everything(model_path, content, reason):
    if content:
        model_path.write_bytes(content)

    text = "We use cookies and your location.\n\nWe may use your camera."
    data = analyze(text)
    alerts = [a for r in data["results"] for a in r["alerts"]]

    assert data["detector"]["mode"] == "rules_only"
    assert data["detector"]["reason"] == reason
    assert "keyword rules" in data["detector"]["message"]
    assert [r["labels"] for r in data["results"]] == [
        ["location", "cookies"], ["camera"],
    ]
    assert {a["detected_by"] for a in alerts} == {"rule"}
    assert [a["keyword"] for a in alerts] == ["location", "cookies", "camera"]


def test_model_from_another_sklearn_version_is_not_used(model_path):
    from sklearn.linear_model import LogisticRegression

    model = LogisticRegression().fit([[0], [1]], [0, 1])
    content = pickle.dumps(model)
    import sklearn

    old = content.replace(sklearn.__version__.encode(), b"0.0.1")
    assert old != content
    model_path.write_bytes(old)
    assert load_model() == (None, "wrong_version")


def test_note_is_added_but_finding_stays(fake_model):
    denial = "We do not share data with partners."
    [[finding]] = detect([denial])
    assert finding["label"] == "third_party_sharing"
    assert finding["note"] == SHARING_NOTE

    [findings] = detect([CLAUSE])
    assert [f["note"] for f in findings] == [None, None]


def test_old_api_fields_are_still_there(fake_model):
    data = analyze(CLAUSE)
    assert {"total_clauses", "results", "summary"} <= set(data)
    assert {"clause", "source", "labels", "alerts"} <= set(data["results"][0])
    assert OLD_ALERT_FIELDS <= set(data["results"][0]["alerts"][0])
    assert data["summary"] == {"high": 2, "medium": 0, "low": 0}


def test_empty_text_has_no_findings(fake_model):
    assert analyze("Privacy Policy")["results"] == []


@pytest.mark.parametrize("label", load_cutoffs())
def test_every_rule_finding_has_a_keyword_and_sentence(label, model_path):
    for keyword in RULES[label]:
        clause = f"Hello there. We use {keyword} here."
        [findings] = detect([clause])
        found = {f["label"]: f for f in findings}[label]
        assert found["keyword"]
        assert found["highlight"] == f"We use {keyword} here."


def test_training_command_explains_a_missing_dataset(tmp_path):
    code = (
        "import sys; from pathlib import Path; from ai.evaluation import data;"
        "data.ZIP_PATH = Path(sys.argv[1]); from ai.train_model import main; main()"
    )
    result = subprocess.run(
        [sys.executable, "-c", code, str(tmp_path / "none.zip")],
        cwd=detector.ROOT, capture_output=True, text=True,
    )
    assert result.returncode == 1
    assert "usableprivacy.org" in result.stderr


@pytest.mark.skipif(not detector.MODEL_PATH.exists(), reason="model not trained")
def test_real_model():
    load_model.cache_clear()
    [[finding]] = detect(["We collect your precise GPS location."])
    assert finding["label"] == "location"
    assert finding["score"] >= load_cutoffs()["location"]
    frozen = json.loads(detector.SETTINGS_PATH.read_text())
    assert list(load_cutoffs().values()) == frozen["tfidf"]["thresholds"]
