import numpy as np
import pytest

from ai.evaluation import data
from ai.evaluation.data import FIRST_PARTY, LABELS, THIRD_PARTY, practice_labels, vote
from ai.evaluation.metrics import (
    bootstrap, count_by_company, macro_f1, pick_model,
)
from backend.annotation.label_suggester import RULES


def attributes(**values):
    names = {
        "info": "Personal Information Type",
        "purpose": "Purpose",
        "does": "Does/Does Not",
        "entity": "Third Party Entity",
        "action": "Action Third Party",
    }
    return {names[k]: {"value": v} for k, v in values.items()}


LOCATION = attributes(info="Location")
NO_LOCATION = attributes(info="Location", does="Does Not")


def test_labels_are_real_sentinelai_labels():
    assert set(LABELS) <= set(RULES)


@pytest.mark.parametrize("info, label", [
    ("Location", "location"),
    ("Cookies and tracking elements", "cookies"),
    ("IP address and device IDs", "device_information"),
    ("Computer information", "device_information"),
    ("Financial", "payment_information"),
])
def test_information_type_mapping(info, label):
    assert practice_labels(FIRST_PARTY, attributes(info=info)) == {label}


@pytest.mark.parametrize("info", ["Contact", "Health", "User online activities"])
def test_unmapped_types_are_not_forced(info):
    assert practice_labels(FIRST_PARTY, attributes(info=info)) == set()


def test_analytics_comes_from_purpose():
    assert practice_labels(
        FIRST_PARTY, attributes(purpose="Analytics/Research")
    ) == {"analytics"}


def test_third_party_practice_keeps_information_type():
    assert practice_labels(THIRD_PARTY, attributes(
        info="Financial", entity="Named third party", action="Receive/Shared with"
    )) == {"third_party_sharing", "payment_information"}


@pytest.mark.parametrize("values, shared", [
    ({"entity": "Other part of company/affiliate"}, True),
    ({"entity": "Public"}, False),
    ({"entity": "Other users"}, False),
    ({"entity": "Unnamed third party", "action": "See"}, False),
])
def test_what_counts_as_sharing(values, shared):
    labels = practice_labels(THIRD_PARTY, attributes(**values))
    assert ("third_party_sharing" in labels) == shared


def test_other_categories_are_ignored():
    assert practice_labels("Data Security", LOCATION) == set()


def test_two_of_three_annotators_is_enough():
    labels, contested, _ = vote([
        ("a", FIRST_PARTY, LOCATION), ("b", THIRD_PARTY, LOCATION),
    ])
    assert "location" in labels
    assert "location" not in contested


def test_one_annotator_marking_it_twice_is_one_vote():
    labels, contested, _ = vote([
        ("a", FIRST_PARTY, LOCATION), ("a", FIRST_PARTY, LOCATION),
    ])
    assert labels == set()
    assert contested == {"location"}


def test_does_not_collect_is_not_a_positive():
    labels, contested, denied = vote([
        (who, FIRST_PARTY, NO_LOCATION) for who in "abc"
    ])
    assert (labels, contested, denied) == (set(), set(), {"location"})


def test_denial_does_not_add_to_a_positive_vote():
    labels, contested, denied = vote([
        ("a", FIRST_PARTY, LOCATION), ("b", FIRST_PARTY, NO_LOCATION),
    ])
    assert (labels, contested, denied) == (set(), {"location"}, set())


def test_agreed_label_survives_an_exception_marked_does_not():
    labels, _, denied = vote([
        ("a", FIRST_PARTY, LOCATION), ("b", FIRST_PARTY, LOCATION),
        ("a", FIRST_PARTY, NO_LOCATION), ("b", FIRST_PARTY, NO_LOCATION),
    ])
    assert labels == {"location"}
    assert denied == set()


def test_no_company_in_both_training_and_test():
    split = data.load_split()
    test, folds, group = set(split["test"]), split["folds"], split["groups"]

    assert len(test) == 23 and len(folds) == 92
    assert not test & set(folds)
    assert not test & set(split["prompt_examples_allowed"])
    # Related companies count as the same company.
    assert not {group[c] for c in test} & {group[c] for c in folds}
    for name in set(group.values()):
        assert len({folds[c] for c in folds if group[c] == name}) <= 1


@pytest.mark.skipif(not data.ZIP_PATH.exists(), reason="OPP-115 not downloaded")
def test_real_dataset_matches_the_approved_mapping_and_split():
    segments = data.load_segments()
    counts = data.label_matrix(segments).sum(0).tolist()

    assert len(segments) == 3792
    assert dict(zip(LABELS, counts)) == {
        "location": 109, "cookies": 308, "device_information": 217,
        "payment_information": 107, "analytics": 327, "third_party_sharing": 821,
    }
    assert data.make_split(segments) == data.load_split()

    test = set(data.load_split()["test"])
    development, _ = data.development_set()
    assert not test & {s.company for s in development}
    assert not {s.text for s in segments if s.company in test
                and len(s.text.split()) >= 12} & {s.text for s in development}


def test_macro_f1_and_company_bootstrap():
    truth = np.array([[1, 0], [1, 1], [0, 1]], bool)
    guess = np.array([[1, 0], [0, 1], [0, 1]], bool)
    assert macro_f1(truth, guess) == pytest.approx((2 / 3 + 1) / 2)

    counts = count_by_company(truth, guess, ["x", "x", "y"])
    assert counts.shape == (2, 2, 3)
    assert np.nanmax(bootstrap({"m": counts}, samples=50)["m"]) <= 1


def test_slower_model_needs_a_clear_gain():
    rng = np.random.default_rng(0)
    base = rng.normal(0.5, 0.01, (500, 6))
    order = ["simple", "same", "better"]
    chosen, steps = pick_model(order, {
        "simple": base, "same": base + rng.normal(0, 0.05, (500, 6)),
        "better": base + 0.2,
    })
    assert chosen == "better"
    assert [s["switch"] for s in steps] == [False, True]
