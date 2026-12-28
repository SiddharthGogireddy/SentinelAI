"""Scores and confidence intervals. Companies, not segments, are resampled."""

import numpy as np


def count_by_company(truth, predicted, companies):
    """Array of (company, label, [true pos, false pos, false neg])."""

    companies = np.asarray(companies)
    hits = np.stack(
        [truth & predicted, ~truth & predicted, truth & ~predicted], axis=-1
    ).astype(float)

    return np.stack([hits[companies == c].sum(0) for c in sorted(set(companies))])


def f1(counts):
    """F1 from (..., [tp, fp, fn]). NaN if a label never occurs."""

    tp, fp, fn = np.moveaxis(counts, -1, 0)
    size = 2 * tp + fp + fn
    return np.divide(2 * tp, size, out=np.full_like(tp, np.nan), where=size > 0)


def macro_f1(truth, predicted):
    return float(np.nanmean(f1(count_by_company(truth, predicted, [0] * len(truth))[0])))


def per_label(truth, predicted):
    tp, fp, fn = np.moveaxis(
        count_by_company(truth, predicted, [0] * len(truth))[0], -1, 0
    )
    return {
        "precision": tp / np.maximum(tp + fp, 1),
        "recall": tp / np.maximum(tp + fn, 1),
        "f1": f1(np.stack([tp, fp, fn], -1)),
        "support": tp + fn,
    }


def bootstrap(counts_by_method: dict, samples=10_000, seed=42) -> dict:
    """
    F1 per label for each method in each resample: {name: (samples, labels)}.

    Every method sees the same resampled companies, so differences are paired.
    """

    n = len(next(iter(counts_by_method.values())))
    weights = np.random.default_rng(seed).multinomial(n, [1 / n] * n, size=samples)

    return {
        name: f1(np.einsum("sc,clk->slk", weights, counts))
        for name, counts in counts_by_method.items()
    }


def interval(values):
    return [float(v) for v in np.nanpercentile(values, [2.5, 97.5])]


def choose_thresholds(truth, scores):
    """Per-label cutoff with the best F1 on held-out predictions."""

    grid = np.arange(0.02, 0.985, 0.01)
    best = []

    for k in range(truth.shape[1]):
        results = [
            f1(np.array([
                (truth[:, k] & (scores[:, k] >= t)).sum(),
                (~truth[:, k] & (scores[:, k] >= t)).sum(),
                (truth[:, k] & (scores[:, k] < t)).sum(),
            ], dtype=float))
            for t in grid
        ]
        best.append(round(float(grid[int(np.nanargmax(results))]), 2))

    return best


def pick_model(order, bootstrapped):
    """
    The rule agreed before the test: start with the simplest model and move to
    a slower one only if the 95% interval of its macro-F1 gain is above zero.
    """

    chosen, steps = order[0], []

    for name in order[1:]:
        gain = np.nanmean(bootstrapped[name], 1) - np.nanmean(bootstrapped[chosen], 1)
        low, high = interval(gain)
        steps.append({"from": chosen, "to": name, "gain_95": [low, high],
                      "switch": low > 0})
        if low > 0:
            chosen = name

    return chosen, steps
