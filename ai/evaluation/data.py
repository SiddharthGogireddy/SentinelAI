"""
Read OPP-115 and turn its annotations into SentinelAI labels.

The dataset (Wilson et al., ACL 2016) is for non-commercial research use and
is not in this repository. Download OPP-115_v1_0.zip from
https://usableprivacy.org/data into ai/datasets/raw/.
"""

import csv
import html
import io
import json
import random
import re
import zipfile
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
ZIP_PATH = ROOT / "ai/datasets/raw/OPP-115_v1_0.zip"
SPLIT_PATH = Path(__file__).with_name("splits.json")

LABELS = [
    "location",
    "cookies",
    "device_information",
    "payment_information",
    "analytics",
    "third_party_sharing",
]

FIRST_PARTY = "First Party Collection/Use"
THIRD_PARTY = "Third Party Sharing/Collection"

INFORMATION_TYPES = {
    "Location": "location",
    "Cookies and tracking elements": "cookies",
    "IP address and device IDs": "device_information",
    "Computer information": "device_information",
    "Financial": "payment_information",
}

MIN_VOTES = 2
SEED = 42

# Same owner, so their policies may share wording.
SAME_OWNER = [
    ("105_amazon.com", "21_imdb.com"),
    ("70_meredith.com", "1666_wsmv.com"),
    ("144_style.com", "303_reddit.com"),
    ("144_style.com", "1164_acbj.com"),
]
SIMILAR_TEXT = 0.2


@dataclass(frozen=True)
class Segment:
    company: str
    index: int
    text: str
    labels: frozenset
    contested: frozenset  # chosen by exactly one annotator
    denied: frozenset  # at least two annotators say the company does NOT do it

    @property
    def id(self):
        return f"{self.company}#{self.index}"


def practice_labels(category: str, attributes: dict) -> set:
    """Labels that one annotated practice is about."""

    if category not in (FIRST_PARTY, THIRD_PARTY):
        return set()

    def value(name):
        return attributes.get(name, {}).get("value")

    labels = set()

    if value("Personal Information Type") in INFORMATION_TYPES:
        labels.add(INFORMATION_TYPES[value("Personal Information Type")])

    if value("Purpose") == "Analytics/Research":
        labels.add("analytics")

    if (
        category == THIRD_PARTY
        and value("Third Party Entity") not in ("Other users", "Public")
        and value("Action Third Party") != "See"
    ):
        labels.add("third_party_sharing")

    return labels


def is_denial(attributes: dict) -> bool:
    return attributes.get("Does/Does Not", {}).get("value") == "Does Not"


def vote(practices) -> tuple:
    """
    Combine (annotator, category, attributes) rows for one segment.

    Returns (labels, contested, denied). Each annotator has one vote per
    label, however many practices they marked. "Does Not" practices never
    count as votes for a label.
    """

    does = defaultdict(set)
    does_not = defaultdict(set)

    for annotator, category, attributes in practices:
        votes = does_not if is_denial(attributes) else does
        for label in practice_labels(category, attributes):
            votes[label].add(annotator)

    labels = frozenset(k for k, v in does.items() if len(v) >= MIN_VOTES)
    contested = frozenset(k for k, v in does.items() if len(v) == 1)
    denied = frozenset(
        k for k, v in does_not.items() if len(v) >= MIN_VOTES
    ) - labels

    return labels, contested, denied


def clean(text: str) -> str:
    return " ".join(html.unescape(re.sub("<[^>]+>", " ", text)).split())


def load_segments(path=ZIP_PATH) -> list:
    segments = []

    with zipfile.ZipFile(path) as archive:

        def read(name):
            return archive.read(name).decode("utf-8", errors="replace")

        names = sorted(
            n for n in archive.namelist()
            if re.fullmatch(r"OPP-115/annotations/[^/]+\.csv", n)
        )

        for name in names:
            company = Path(name).stem
            practices = defaultdict(list)

            for row in csv.reader(io.StringIO(read(name), newline="")):
                practices[int(row[4])].append((row[2], row[5], json.loads(row[6])))

            policy = read(f"OPP-115/sanitized_policies/{company}.html")

            for index, text in enumerate(policy.split("|||")):
                segments.append(
                    Segment(company, index, clean(text), *vote(practices[index]))
                )

    return segments


def group_companies(segments: list) -> dict:
    """Map each company to a group; related companies share a group."""

    from sklearn.feature_extraction.text import TfidfVectorizer

    companies = sorted({s.company for s in segments})
    texts = [
        " ".join(s.text for s in segments if s.company == c) for c in companies
    ]
    matrix = TfidfVectorizer(ngram_range=(3, 3), binary=True).fit_transform(texts)
    similarity = np.triu((matrix @ matrix.T).toarray(), 1)

    pairs = [
        (companies[i], companies[j])
        for i, j in zip(*np.where(similarity >= SIMILAR_TEXT))
    ]
    group = {c: c for c in companies}

    for a, b in pairs + SAME_OWNER:
        keep, drop = group[a], group[b]
        for c in companies:
            if group[c] == drop:
                group[c] = keep

    return group


def divide(segments: list, group: dict, fractions: list, seed=SEED) -> dict:
    """
    Assign whole groups to parts with about the given fractions of companies.

    Of 2000 seeded shuffles, keeps the one with the most even share of
    segments and labels. Looks at label counts only, never at model results.
    """

    companies = sorted({s.company for s in segments})
    members = defaultdict(list)
    for c in companies:
        members[group[c]].append(c)

    counts = {c: np.zeros(1 + len(LABELS)) for c in companies}
    for s in segments:
        counts[s.company] += [1] + [label in s.labels for label in LABELS]

    total = sum(counts.values())
    target = np.array(fractions)
    limits = np.cumsum(fractions) * len(companies) - 1e-9
    rng = random.Random(seed)
    best_error, best = None, None

    for _ in range(2000):
        order = sorted(members)
        rng.shuffle(order)
        assigned, done = {}, 0

        for name in order:
            part = min(int(np.sum(done >= limits)), len(fractions) - 1)
            for c in members[name]:
                assigned[c] = part
            done += len(members[name])

        share = np.array([
            sum((counts[c] for c in companies if assigned[c] == p),
                np.zeros(1 + len(LABELS)))
            for p in range(len(fractions))
        ]) / total
        error = ((share - target[:, None]) ** 2 / target[:, None]).sum()

        if best_error is None or error < best_error:
            best_error, best = error, assigned

    return best


def make_split(segments: list) -> dict:
    """23 locked test companies, and 5 folds over the other 92."""

    group = group_companies(segments)
    parts = divide(segments, group, [0.7, 0.1, 0.2])
    test = sorted(c for c, part in parts.items() if part == 2)
    development = [s for s in segments if s.company not in test]

    return {
        "seed": SEED,
        "test": test,
        "folds": divide(development, group, [0.2] * 5),
        # Prompt examples come from these: never test, never the old validation.
        "prompt_examples_allowed": sorted(c for c, p in parts.items() if p == 0),
        "groups": group,
    }


def load_split() -> dict:
    return json.loads(SPLIT_PATH.read_text(encoding="utf-8"))


def development_set() -> tuple:
    """Development segments and their fold numbers. Never returns test data."""

    folds = load_split()["folds"]
    segments = [s for s in load_segments() if s.company in folds]
    return segments, np.array([folds[s.company] for s in segments])


def label_matrix(segments: list) -> np.ndarray:
    return np.array([[label in s.labels for label in LABELS] for s in segments])
