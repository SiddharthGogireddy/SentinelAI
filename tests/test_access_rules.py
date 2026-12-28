import pickle

import pytest

from backend.annotation.label_suggester import suggest_labels
from backend.services import detector
from backend.services.access_rules import ACCESS_RULES, matched_access
from backend.services.detector import detect, load_cutoffs, load_model


def found(clause):
    return [label for label in ACCESS_RULES if matched_access(label, clause)]


@pytest.fixture(params=["with model", "rules only"])
def mode(request, monkeypatch, tmp_path):
    """Runs a test with a model that finds nothing, and without a model."""

    path = tmp_path / "tfidf.pkl"
    if request.param == "with model":
        path.write_bytes(pickle.dumps(QuietModel()))
    monkeypatch.setattr(detector, "MODEL_PATH", path)
    load_model.cache_clear()
    yield request.param
    load_model.cache_clear()


class QuietModel:
    def predict_proba(self, texts):
        import numpy as np

        return np.zeros((len(texts), len(load_cutoffs())))


FALSE_ALARMS = [
    ("clipboard", "You can request a copy of your personal data."),
    ("clipboard", "You must submit a completed copy of our form."),
    ("camera", "We collect video reviews and show video advertising."),
    ("camera", "We remember which videos you have viewed."),
    ("camera", "Our offices have security cameras and a security camera system."),
    ("microphone", "We want to give you a way to voice questions or concerns."),
    ("storage", "Cookies are small text files stored on your device."),
    ("storage", "We gather certain information and store it in log files."),
    ("storage", "No method of electronic storage is 100% secure."),
    ("storage", "You have the right to file a complaint."),
    ("photos", "Web beacons are tiny graphic images placed in our emails."),
    ("contacts", "This will only affect future contacts."),
    ("contacts", "You can share your location with your contacts."),
]


@pytest.mark.parametrize("label, clause", FALSE_ALARMS)
def test_common_words_are_not_flagged(label, clause, mode):
    [findings] = detect([clause])
    assert label not in [f["label"] for f in findings]


def test_the_old_rules_did_flag_them():
    flagged = [label in suggest_labels(clause) for label, clause in FALSE_ALARMS]
    assert flagged.count(False) == 1  # "file a complaint" was never flagged


@pytest.mark.parametrize("label, clause", [
    ("camera", "The app needs access to your camera."),
    ("camera", "We process your video calls."),
    ("microphone", "We may use your device's microphone."),
    ("microphone", "We store voice recordings to improve the service."),
    ("microphone", "You can make audio and video calls."),
    ("contacts", "We may upload your address book."),
    ("contacts", "With permission, we access your contacts."),
    ("contacts", "We store your device\u2019s contact list."),
    ("photos", "We ask for access to your photo library."),
    ("photos", "We process the photos you upload."),
])
def test_access_is_flagged_with_its_words_and_sentence(label, clause, mode):
    [findings] = detect(["Hello there. " + clause])
    finding = {f["label"]: f for f in findings}[label]
    assert finding["detected_by"] == "rule"
    assert finding["keyword"] in clause.lower().replace("\u2019", "'")
    assert finding["highlight"] == clause


@pytest.mark.parametrize("clause, expected", [
    ("We do not access your camera or microphone.", []),
    ("We don\u2019t upload your contacts.", []),
    ("We do not access your camera without your consent.", ["camera"]),
    ("We do not sell data, but we access your contacts.", ["contacts"]),
])
def test_negation_still_works(clause, expected):
    assert found(clause) == expected


@pytest.mark.parametrize("clause", [
    "The app may read your clipboard.",
    "We store the files you upload to our cloud storage.",
])
def test_removed_types_are_never_reported(clause, mode):
    assert {"storage", "clipboard"} & set(suggest_labels(clause))
    [findings] = detect([clause])
    assert not {"storage", "clipboard"} & {f["label"] for f in findings}


def test_other_labels_still_use_the_old_rules():
    assert not set(ACCESS_RULES) & set(load_cutoffs())
    assert detector.rule_labels("We use cookies and your camera.") == [
        "cookies", "camera",
    ]
