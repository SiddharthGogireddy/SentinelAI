"""
Finds risks in clauses: a trained model for six labels, rules for the rest.

The other four labels always use the rules in access_rules.py. Without a model,
the older rules in label_suggester.py cover the model's six labels.

The model file is not in the repository because of the dataset's license.
See "Train the model" in the README.
"""

import json
import logging
import pickle
import warnings
from functools import lru_cache
from pathlib import Path

from backend.annotation.label_suggester import (
    PATTERNS,
    SEGMENT,
    is_negated,
    suggest_labels,
)
from backend.preprocess.clause_splitter import split_into_sentences
from backend.services.access_rules import ACCESS_RULES, matched_access
from backend.services.sharing_negation import sharing_is_denied

ROOT = Path(__file__).resolve().parents[2]
MODEL_PATH = ROOT / "ai/models/opp115/tfidf.pkl"
SETTINGS_PATH = ROOT / "ai/evaluation/frozen.json"

SHARING_NOTE = "This clause also says some data is not shared. Read it carefully."

NOTICES = {
    "missing": "The trained model is not installed",
    "wrong_version": "The trained model was made with another scikit-learn version",
    "unreadable": "The trained model could not be loaded",
}

logger = logging.getLogger(__name__)


@lru_cache
def load_model() -> tuple:
    """(model, None), or (None, reason) if the rules have to do all the work."""

    if not MODEL_PATH.exists():
        return None, "missing"

    try:
        from sklearn.exceptions import InconsistentVersionWarning

        with warnings.catch_warnings():
            warnings.simplefilter("error", InconsistentVersionWarning)
            # Pickle runs code, so only ever load the file you trained yourself.
            model = pickle.loads(MODEL_PATH.read_bytes())
            model.predict_proba(["We use cookies."])

        return model, None

    except InconsistentVersionWarning:
        logger.warning("%s: wrong scikit-learn version", MODEL_PATH)
        return None, "wrong_version"

    except Exception:
        logger.exception("Could not load %s", MODEL_PATH)
        return None, "unreadable"


@lru_cache
def load_cutoffs() -> dict:
    """The tested cutoff for each label the model handles."""

    frozen = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
    return dict(zip(frozen["labels"], frozen["tfidf"]["thresholds"], strict=True))


def detector_status() -> dict:
    _, reason = load_model()

    if reason is None:
        return {"mode": "model_and_rules", "reason": None, "message": None}

    return {
        "mode": "rules_only",
        "reason": reason,
        "message": f"{NOTICES[reason]}, so keyword rules were used for every "
                   "risk type. Results are less accurate.",
    }


def matched_keyword(label: str, text: str) -> str | None:
    """The first words that make the rules report `label`."""

    if label in ACCESS_RULES:
        return matched_access(label, text)

    for segment in SEGMENT.split(text.lower().replace("\u2019", "'")):
        for match in PATTERNS[label].finditer(segment):
            if not is_negated(segment, match.start()):
                return match.group()

    return None


def rule_labels(clause: str) -> list[str]:
    """Labels the rules find, including those the model may cover."""

    return [
        label for label in suggest_labels(clause) if label in load_cutoffs()
    ] + [label for label in ACCESS_RULES if matched_access(label, clause)]


def rule_finding(label: str, clause: str) -> dict:
    return {
        "label": label,
        "detected_by": "rule",
        "score": None,
        "keyword": matched_keyword(label, clause),
        "highlight": next(
            (s for s in split_into_sentences(clause) if matched_keyword(label, s)),
            None,
        ),
    }


def model_findings(model, clauses: list[str]) -> list[list[dict]]:
    """
    Whole clauses decide what is flagged. Sentences are only scored
    afterwards, to choose which one to highlight.
    """

    cutoffs = load_cutoffs()
    findings = []

    for clause, scores in zip(clauses, model.predict_proba(clauses), strict=True):

        flagged = [
            (column, label, float(score))
            for column, (label, score) in enumerate(zip(cutoffs, scores, strict=True))
            if score >= cutoffs[label]
        ]
        sentences = split_into_sentences(clause) if flagged else []
        by_sentence = model.predict_proba(sentences) if sentences else None

        findings.append([
            {
                "label": label,
                "detected_by": "model",
                "score": round(score, 3),
                "keyword": None,
                "highlight": sentences[by_sentence[:, column].argmax()],
            }
            for column, label, score in flagged
        ])

    return findings


def detect(clauses: list[str]) -> list[list[dict]]:
    """Findings for each clause, in the order of the rules' labels."""

    if not clauses:
        return []

    model, _ = load_model()
    from_model = model_findings(model, clauses) if model else [[] for _ in clauses]
    model_labels = load_cutoffs() if model else {}
    results = []

    for clause, findings in zip(clauses, from_model, strict=True):

        findings = findings + [
            rule_finding(label, clause)
            for label in rule_labels(clause)
            if label not in model_labels
        ]

        for finding in findings:
            shares = finding["label"] == "third_party_sharing"
            finding["note"] = (
                SHARING_NOTE if shares and sharing_is_denied(clause) else None
            )

        results.append(
            sorted(findings, key=lambda f: list(PATTERNS).index(f["label"]))
        )

    return results
