"""
Train the model that the app uses, from a downloaded copy of OPP-115.

    python -m ai.train_model [--force]

Download OPP-115_v1_0.zip from https://usableprivacy.org/data and put it in
ai/datasets/raw/ first. Uses the frozen settings and the 92 training
companies. The 23 test companies are left out.
"""

import json
import pickle
import sys

from ai.evaluation import data
from ai.evaluation.models import build_tfidf
from backend.services.detector import MODEL_PATH, SETTINGS_PATH


def main():
    if not data.ZIP_PATH.exists():
        sys.exit(
            f"Dataset not found: {data.ZIP_PATH}\n"
            "Download OPP-115_v1_0.zip from https://usableprivacy.org/data"
        )

    if MODEL_PATH.exists() and "--force" not in sys.argv:
        sys.exit(f"{MODEL_PATH} already exists. Use --force to replace it.")

    segments, _ = data.development_set()
    settings = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))["tfidf"]["settings"]
    model = build_tfidf(**settings)
    model.fit([s.text for s in segments], data.label_matrix(segments))

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    MODEL_PATH.write_bytes(pickle.dumps(model))
    print(f"Trained on {len(segments)} segments from 92 companies: {MODEL_PATH}")


if __name__ == "__main__":
    main()
