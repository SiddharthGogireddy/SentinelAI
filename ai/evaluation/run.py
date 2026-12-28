"""
Compare the rules, TF-IDF, DistilBERT and a local LLM on OPP-115.

From the project root, with .venv-gpu:
    python -m ai.evaluation.run tune-tfidf | tune-bert
    python -m ai.evaluation.run train      final models on all 92 companies
    python -m ai.evaluation.run freeze     write frozen.json
    python -m ai.evaluation.run predict METHOD
    python -m ai.evaluation.run score      once, when every method is done

Nothing before `predict` uses the test companies, and nothing before `score`
compares a prediction with a test label.
"""

import hashlib
import itertools
import json
import pickle
import sys
import time
from pathlib import Path

import numpy as np

from ai.evaluation import data, metrics, models
from ai.evaluation.data import LABELS, ROOT

HERE = Path(__file__).parent
WORK = ROOT / "ai/datasets/processed/opp115"  # gitignored
MODELS = ROOT / "ai/models/opp115"  # gitignored
FROZEN = HERE / "frozen.json"
RESULTS = HERE / "results.json"

SEEDS = [42, 43, 44]
# (learning rate, planned epochs). The best result was at the edge of this grid.
BERT_GRID = [(2e-5, 6), (3e-5, 6), (5e-5, 6)]
# Fixed in advance: tuning stopped before any prompt had been scored.
LLM_PROMPT = {"strict": True, "examples": 8}
LLM = "llama3.2:3b"
# Simplest and fastest first.
ORDER = ["rules", "tfidf", "distilbert", "llm"]


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=1) + "\n", encoding="utf-8")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def with_thresholds(truth, scores):
    cutoffs = metrics.choose_thresholds(truth, scores)
    return cutoffs, metrics.macro_f1(truth, scores >= np.array(cutoffs))


# --- Tuning: development companies only --------------------------------------

def tfidf_fold(settings, texts, truth, folds, k):
    model = models.build_tfidf(**settings)
    model.fit([t for t, f in zip(texts, folds) if f != k], truth[folds != k])
    return model.predict_proba([t for t, f in zip(texts, folds) if f == k])


def tune_tfidf():
    from joblib import Parallel, delayed

    segments, folds = data.development_set()
    texts, truth = [s.text for s in segments], data.label_matrix(segments)
    grid = [
        dict(ngrams=n, C=c, class_weight=w, characters=ch)
        for n, c, w, ch in itertools.product(
            [1, 2], [1, 3, 10, 30], [None, "balanced"], [False, True])
    ]
    held_out = Parallel(n_jobs=6)(
        delayed(tfidf_fold)(g, texts, truth, folds, k)
        for g in grid for k in range(5)
    )
    runs = []

    for i, settings in enumerate(grid):
        scores = np.zeros(truth.shape)
        for k in range(5):
            scores[folds == k] = held_out[i * 5 + k]
        cutoffs, score = with_thresholds(truth, scores)
        runs.append({"settings": settings, "thresholds": cutoffs, "cv_macro_f1": score})

    runs.sort(key=lambda r: -r["cv_macro_f1"])
    write(WORK / "tune_tfidf.json", runs)
    for r in runs[:5] + runs[-1:]:
        print(round(r["cv_macro_f1"], 3), r["settings"])


def tune_bert():
    segments, folds = data.development_set()
    texts, truth = [s.text for s in segments], data.label_matrix(segments)
    runs = []

    for lr, planned in BERT_GRID:
        scores = np.zeros((planned, *truth.shape))

        for k in range(5):
            start = time.time()
            saved = WORK / f"bert_{lr}_{planned}_{k}.npy"

            if not saved.exists():
                bert = models.new_bert(SEEDS[0])
                held = [t for t, f in zip(texts, folds) if f == k]
                epochs = []
                bert.fit(
                    [t for t, f in zip(texts, folds) if f != k], truth[folds != k],
                    lr, planned, planned, SEEDS[0],
                    after_epoch=lambda _: epochs.append(bert.predict(held)),
                )
                WORK.mkdir(parents=True, exist_ok=True)
                np.save(saved, np.stack(epochs))

            scores[:, folds == k] = np.load(saved)
            print(f"lr {lr} of {planned} fold {k}: {time.time() - start:.0f}s", flush=True)

        for epoch in range(planned):
            cutoffs, score = with_thresholds(truth, scores[epoch])
            runs.append({
                "settings": {"lr": lr, "planned_epochs": planned,
                             "stop_epoch": epoch + 1},
                "thresholds": cutoffs, "cv_macro_f1": score,
            })
            print(lr, planned, epoch + 1, round(score, 3), flush=True)

    runs.sort(key=lambda r: -r["cv_macro_f1"])
    write(WORK / "tune_bert.json", runs)


def pick_examples(segments, count):
    """
    Short, unanimous-enough segments from the allowed training companies:
    one per label, then a denial and an unlabelled one, then a second round.
    """

    import random

    allowed = set(data.load_split()["prompt_examples_allowed"])
    pool = [
        s for s in segments
        if s.company in allowed and not s.contested and 15 <= len(s.text.split()) <= 60
    ]
    random.Random(data.SEED).shuffle(pool)
    wanted = [lambda s, n=n: n in s.labels for n in LABELS] + [
        lambda s: "third_party_sharing" in s.denied and not s.labels,
        lambda s: not s.labels and not s.denied,
    ]
    chosen = []

    for test in itertools.cycle(wanted):
        if len(chosen) == count:
            return chosen
        used = {s.company for s in chosen}
        chosen.append(next(s for s in pool if test(s) and s.company not in used))


# --- Final models and freezing -------------------------------------------------

def best(name):
    return max(read(WORK / f"tune_{name}.json"), key=lambda r: r["cv_macro_f1"])


def train():
    segments, _ = data.development_set()
    texts, truth = [s.text for s in segments], data.label_matrix(segments)
    MODELS.mkdir(parents=True, exist_ok=True)

    tfidf = models.build_tfidf(**best("tfidf")["settings"]).fit(texts, truth)
    (MODELS / "tfidf.pkl").write_bytes(pickle.dumps(tfidf))

    for seed in SEEDS:
        start = time.time()
        models.new_bert(seed).fit(
            texts, truth, seed=seed, **best("bert")["settings"]
        ).save(MODELS / f"distilbert-{seed}")
        print(f"DistilBERT seed {seed}: {time.time() - start:.0f}s", flush=True)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tracked_files():
    names = ["ai/evaluation/data.py", "ai/evaluation/metrics.py",
             "ai/evaluation/models.py", "ai/evaluation/run.py",
             "ai/evaluation/splits.json",
             "backend/annotation/label_suggester.py"]
    names += ["ai/models/opp115/tfidf.pkl"]
    names += [f"ai/models/opp115/distilbert-{s}/model.safetensors" for s in SEEDS]
    return {n: sha(ROOT / n) for n in names}


def example_segments(ids):
    segments, _ = data.development_set()
    found = {s.id: s for s in segments}
    return [found[i] for i in ids]


def freeze():
    if FROZEN.exists():
        sys.exit("frozen.json already exists")

    import requests

    segments, _ = data.development_set()
    examples = pick_examples(segments, LLM_PROMPT["examples"])
    tags = requests.get(models.OLLAMA.replace("/chat", "/tags"), timeout=10).json()
    digests = {m["name"]: m["digest"] for m in tags["models"]}

    write(FROZEN, {
        "frozen_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "labels": LABELS,
        "test_companies": data.load_split()["test"],
        "tfidf": best("tfidf"),
        "distilbert": {**best("bert"), "base": models.BERT_NAME, "seeds": SEEDS,
                       "scored_seed": SEEDS[0], "max_tokens": models.MAX_TOKENS,
                       "overlap": models.OVERLAP},
        "llm": {"settings": {"strict": LLM_PROMPT["strict"],
                             "examples": [e.id for e in examples]},
                "tuned": False, "model": LLM, "digest": digests[LLM],
                "invalid_reply_counts_as": "no labels"},
        "score": {
            "main": "macro-F1 over the 6 labels",
            "interval": "95%, 10000 bootstrap resamples of test companies, seed 42",
            "choice": "Start with the first model in order. Move to a later one only "
                      "if the 95% interval of its macro-F1 gain is above zero.",
            "order": ORDER,
            "mistakes": "5 random wrong label decisions per main method, seed 42",
        },
        "sha256": tracked_files(),
    })
    print(FROZEN.read_text(encoding="utf-8"))


# --- Test ------------------------------------------------------------------------

def test_set():
    frozen = read(FROZEN)
    changed = [n for n, h in frozen["sha256"].items() if sha(ROOT / n) != h]
    if changed:
        sys.exit(f"Changed since freezing: {changed}")
    names = set(frozen["test_companies"])
    return frozen, [s for s in data.load_segments() if s.company in names]


def timed(predict, texts):
    """Predict one text at a time, like the app does, and time each call."""

    predict(texts[:1])
    output, times = [], []
    for text in texts:
        start = time.perf_counter()
        output.append(predict([text])[0])
        times.append(time.perf_counter() - start)
    return np.array(output), times


def predict(method):
    frozen, segments = test_set()
    texts = [s.text for s in segments]
    path = WORK / f"test_{method}.json"
    if path.exists():
        sys.exit(f"{path.name} already exists; the test set is used once")
    extra = {}

    if method == "rules":
        guess, times = timed(models.rules_predict, texts)

    elif method == "tfidf":
        model = pickle.loads((MODELS / "tfidf.pkl").read_bytes())
        scores, times = timed(model.predict_proba, texts)
        guess = scores >= np.array(frozen["tfidf"]["thresholds"])

    elif method == "distilbert":
        cutoffs = np.array(frozen["distilbert"]["thresholds"])
        folder = MODELS / f"distilbert-{SEEDS[0]}"
        scores, times = timed(models.Bert(folder).predict, texts)
        guess = scores >= cutoffs
        extra["cpu_times"] = timed(models.Bert(folder, "cpu").predict, texts[:200])[1]
        extra["other_seeds"] = {
            seed: (models.Bert(MODELS / f"distilbert-{seed}").predict(texts)
                   >= cutoffs).tolist()
            for seed in SEEDS[1:]
        }

    else:
        settings = frozen["llm"]["settings"]
        examples = example_segments(settings["examples"])
        name = frozen[method]["model"]
        partial = WORK / f"test_{method}.partial.jsonl"
        done = partial.read_text().splitlines() if partial.exists() else []
        models.ask_llm(name, "warm up", settings["strict"], examples)

        with partial.open("a") as log:
            for text in texts[len(done):]:
                start = time.perf_counter()
                reply = models.ask_llm(name, text, settings["strict"], examples)
                line = json.dumps([reply, time.perf_counter() - start])
                log.write(line + "\n")
                log.flush()
                done.append(line)

        replies, times = zip(*map(json.loads, done))
        extra["invalid"] = sum(r is None for r in replies)
        guess = np.array([r or [False] * len(LABELS) for r in replies])

    write(path, {"ids": [s.id for s in segments], "predicted": guess.tolist(),
                 "times": list(times), **extra})
    print(method, len(texts), "segments,", round(float(np.median(times)) * 1000, 2),
          "ms median", extra.get("invalid", ""))


def score():
    if RESULTS.exists():
        sys.exit("results.json already exists; the test set is scored once")

    frozen, segments = test_set()
    order = frozen["score"]["order"]
    runs = {m: read(WORK / f"test_{m}.json") for m in order}
    assert all(r["ids"] == [s.id for s in segments] for r in runs.values())

    truth = data.label_matrix(segments)
    guesses = {m: np.array(r["predicted"], bool) for m, r in runs.items()}
    companies = [s.company for s in segments]
    group = data.load_split()["groups"]

    def resample(units, rows=slice(None)):
        units = np.array(units)[rows]
        return metrics.bootstrap({
            m: metrics.count_by_company(truth[rows], g[rows], units)
            for m, g in guesses.items()
        })

    samples = resample(companies)
    families = resample([group[c] for c in companies])
    agreed = np.array([not s.contested for s in segments])
    denied = np.array(["third_party_sharing" in s.denied for s in segments])
    chosen, steps = metrics.pick_model(order, samples)
    result = {
        "chosen": chosen, "steps": steps,
        "steps_resampling_families": metrics.pick_model(order, families)[1],
        "test_segments": len(segments), "agreed_segments": int(agreed.sum()),
        "sharing_denied_segments": int(denied.sum()), "methods": {}, "pairs": {},
    }

    for a, b in itertools.combinations(order, 2):
        gain = np.nanmean(samples[b], 1) - np.nanmean(samples[a], 1)
        result["pairs"][f"{b} minus {a}"] = {
            "gain": metrics.macro_f1(truth, guesses[b]) - metrics.macro_f1(truth, guesses[a]),
            "95": metrics.interval(gain),
        }

    for m, g in guesses.items():
        table = metrics.per_label(truth, g)
        times = np.array(runs[m]["times"]) * 1000
        result["methods"][m] = {
            "macro_f1": metrics.macro_f1(truth, g),
            "macro_f1_95": metrics.interval(np.nanmean(samples[m], 1)),
            "macro_f1_95_families": metrics.interval(np.nanmean(families[m], 1)),
            "macro_f1_agreed_only": metrics.macro_f1(truth[agreed], g[agreed]),
            "sharing_flagged_when_denied": int(g[denied, LABELS.index("third_party_sharing")].sum()),
            "labels": {
                label: {**{k: float(v[i]) for k, v in table.items()},
                        "f1_95": metrics.interval(samples[m][:, i])}
                for i, label in enumerate(LABELS)
            },
            "ms_median": float(np.median(times)), "ms_mean": float(times.mean()),
            "ms_95th": float(np.percentile(times, 95)),
            "invalid_replies": runs[m].get("invalid", 0),
        }

    bert = runs["distilbert"]
    result["distilbert_cpu_ms_median"] = float(np.median(bert["cpu_times"]) * 1000)
    result["distilbert_seed_macro_f1"] = {
        str(SEEDS[0]): result["methods"]["distilbert"]["macro_f1"],
        **{k: metrics.macro_f1(truth, np.array(v, bool))
           for k, v in bert["other_seeds"].items()},
    }

    rng, mistakes = np.random.default_rng(42), []
    for m in ORDER:
        wrong = np.argwhere(guesses[m] != truth)
        for r, c in wrong[rng.choice(len(wrong), min(5, len(wrong)), replace=False)]:
            mistakes.append({
                "method": m, "id": segments[r].id, "label": LABELS[c],
                "kind": "missed" if truth[r, c] else "false alarm",
                "one_annotator_agreed": LABELS[c] in segments[r].contested,
            })
    result["mistakes"] = mistakes

    write(RESULTS, result)
    # With full policy text, so it stays in the gitignored folder.
    text = {s.id: s for s in segments}
    write(WORK / "mistakes_with_text.json", [
        {**x, "text": text[x["id"]].text, "true": sorted(text[x["id"]].labels)}
        for x in mistakes
    ])
    print(RESULTS.read_text(encoding="utf-8"))


def lengths():
    """How many segments a plain 512-token (or shorter) limit would cut off."""

    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(models.BERT_NAME)
    folds = data.load_split()["folds"]
    segments = data.load_segments()
    sizes = np.array([len(tokenizer(s.text)["input_ids"]) for s in segments])
    test = np.array([s.company not in folds for s in segments])
    write(WORK / "lengths.json", {
        name: {"segments": int(rows.sum()), "longest": int(sizes[rows].max()),
               **{f"over_{n}": int((sizes[rows] > n).sum()) for n in (128, 256, 512)}}
        for name, rows in {"development": ~test, "test": test}.items()
    })
    print((WORK / "lengths.json").read_text())


if __name__ == "__main__":
    commands = {
        "tune-tfidf": tune_tfidf, "tune-bert": tune_bert,
        "lengths": lengths, "train": train, "freeze": freeze, "score": score,
        "predict": lambda: predict(sys.argv[2]),
    }
    commands[sys.argv[1]]()
