"""
Two questions about using the TF-IDF model in the app, answered with
cross-validation on the 92 training companies. The 23 test companies are
never loaded into an experiment.

    python -m ai.evaluation.app_experiments

1. Score whole paragraphs or single sentences? A paragraph gets a label if any
   of its sentences does, so both are compared on the same paragraphs.
   Rule: the higher macro-F1 wins, but paragraphs win if the 95% interval of
   the difference includes zero.
2. Drop a third_party_sharing finding when every sharing word is negated?
   Rule: only if there are fewer false flags on segments that annotators agree
   describe no sharing, and F1 for sharing does not drop.
"""

import json
from pathlib import Path

import numpy as np

from ai.evaluation import data, metrics
from ai.evaluation.data import LABELS
from ai.evaluation.models import build_tfidf
from backend.preprocess.clause_splitter import split_into_sentences
from backend.services.sharing_negation import sharing_is_denied

HERE = Path(__file__).parent
SHARING = LABELS.index("third_party_sharing")


def held_out_scores(texts, truth, folds, settings):
    """Scores for each paragraph from a model that never saw its company."""

    whole, best_sentence = np.zeros(truth.shape), np.zeros(truth.shape)

    for k in range(5):
        model = build_tfidf(**settings)
        model.fit([t for t, f in zip(texts, folds) if f != k], truth[folds != k])

        for row in np.flatnonzero(folds == k):
            sentences = split_into_sentences(texts[row])
            scores = model.predict_proba([texts[row], *sentences])
            whole[row], best_sentence[row] = scores[0], scores[1:].max(0)

    return whole, best_sentence


def held_out_decisions(truth, scores, folds):
    """Apply to each fold the cutoffs chosen on the other four."""

    decisions = np.zeros(truth.shape, bool)
    for k in range(5):
        cutoffs = metrics.choose_thresholds(truth[folds != k], scores[folds != k])
        decisions[folds == k] = scores[folds == k] >= np.array(cutoffs)
    return decisions


def compare(truth, companies, before, after, columns):
    """Mean F1 over `columns` for both, and the paired company bootstrap."""

    def mean(guess):
        return float(np.nanmean(metrics.per_label(truth, guess)["f1"][columns]))

    samples = metrics.bootstrap({
        name: metrics.count_by_company(truth, guess, companies)[:, columns]
        for name, guess in {"before": before, "after": after}.items()
    })
    values = {name: np.nanmean(s, 1) for name, s in samples.items()}

    return {
        "before": mean(before), "before_95": metrics.interval(values["before"]),
        "after": mean(after), "after_95": metrics.interval(values["after"]),
        "difference": mean(after) - mean(before),
        "difference_95": metrics.interval(values["after"] - values["before"]),
    }


def main():
    segments, folds = data.development_set()
    test = set(data.load_split()["test"])
    companies = [s.company for s in segments]
    assert not test & set(companies) and len(set(companies)) == 92

    texts, truth = [s.text for s in segments], data.label_matrix(segments)
    settings = json.loads((HERE / "frozen.json").read_text())["tfidf"]["settings"]
    whole, sentence = held_out_scores(texts, truth, folds, settings)
    decisions = {
        "paragraph": held_out_decisions(truth, whole, folds),
        "sentence": held_out_decisions(truth, sentence, folds),
    }

    first = compare(truth, companies, decisions["paragraph"], decisions["sentence"],
                    list(range(len(LABELS))))
    unit = "sentence" if first["difference_95"][0] > 0 else "paragraph"
    first.update(decision=unit, labels={
        name: {k: dict(zip(LABELS, map(float, v))) for k, v in
               metrics.per_label(truth, guess).items()}
        for name, guess in decisions.items()
    })

    without = decisions[unit]
    checked = without.copy()
    checked[:, SHARING] &= ~np.array([sharing_is_denied(t) for t in texts])
    denied = np.array(["third_party_sharing" in s.denied for s in segments])
    dropped = without[:, SHARING] & ~checked[:, SHARING]
    second = compare(truth, companies, without, checked, [SHARING])

    company = np.array(companies)
    rows = [np.flatnonzero(company == c) for c in sorted(set(companies))]
    per_company = np.array([(dropped & denied)[r].sum() for r in rows])
    draws = np.random.default_rng(42).multinomial(92, [1 / 92] * 92, size=10_000)
    second.update(
        denied_segments=int(denied.sum()),
        false_flags_before=int((without[:, SHARING] & denied).sum()),
        false_flags_after=int((checked[:, SHARING] & denied).sum()),
        false_flags_removed_95=metrics.interval(draws @ per_company),
        findings_dropped=int(dropped.sum()),
        correct_findings_dropped=int((dropped & truth[:, SHARING]).sum()),
        precision_recall={
            name: [float(metrics.per_label(truth, g)[k][SHARING])
                   for k in ("precision", "recall")]
            for name, g in {"before": without, "after": checked}.items()
        },
        dropped_ids=[segments[i].id for i in np.flatnonzero(dropped)],
    )
    second["decision"] = "use" if (
        second["false_flags_after"] < second["false_flags_before"]
        and second["difference"] >= 0
    ) else "do not use"

    result = {"paragraph_or_sentence": first, "sharing_negation": second}
    (HERE / "app_experiments.json").write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
