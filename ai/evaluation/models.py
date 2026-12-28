"""The four detectors. Each takes texts and returns a (text, label) array."""

import json
import os
import random

import numpy as np

from ai.evaluation.data import LABELS

BERT_NAME = "distilbert-base-uncased"
MAX_TOKENS = 512
OVERLAP = 128


# --- Rules -----------------------------------------------------------------

def rules_predict(texts):
    from backend.annotation.label_suggester import suggest_labels

    found = [suggest_labels(t) for t in texts]
    return np.array([[label in f for label in LABELS] for f in found])


# --- TF-IDF + logistic regression ------------------------------------------

def build_tfidf(ngrams, C, class_weight, characters):
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.multiclass import OneVsRestClassifier
    from sklearn.pipeline import make_pipeline, make_union

    parts = [TfidfVectorizer(ngram_range=(1, ngrams), min_df=2, sublinear_tf=True)]
    if characters:
        parts.append(TfidfVectorizer(
            analyzer="char_wb", ngram_range=(3, 5), min_df=3, sublinear_tf=True
        ))

    return make_pipeline(
        make_union(*parts),
        OneVsRestClassifier(LogisticRegression(
            C=C, class_weight=class_weight, max_iter=2000
        )),
    )


# --- DistilBERT --------------------------------------------------------------

class Bert:
    """
    Long segments are read as overlapping 512-token windows. A label's score
    is its highest window score, in training as well as in prediction, so no
    text is dropped.
    """

    def __init__(self, source=BERT_NAME, device="cuda"):
        import torch
        from transformers import (
            AutoTokenizer, DistilBertForSequenceClassification,
        )

        self.torch, self.device = torch, device
        self.tokenizer = AutoTokenizer.from_pretrained(source)
        self.model = DistilBertForSequenceClassification.from_pretrained(
            source, num_labels=len(LABELS)
        ).to(device)

    def scores(self, texts):
        torch = self.torch
        batch = self.tokenizer(
            list(texts), truncation=True, max_length=MAX_TOKENS, stride=OVERLAP,
            return_overflowing_tokens=True, padding=True, return_tensors="pt",
        )
        owner = batch["overflow_to_sample_mapping"].to(self.device)

        with torch.autocast("cuda", torch.float16, enabled=self.device == "cuda"):
            windows = self.model(
                input_ids=batch["input_ids"].to(self.device),
                attention_mask=batch["attention_mask"].to(self.device),
            ).logits.float()

        best = torch.full((len(texts), len(LABELS)), -1e4, device=self.device)
        return best.scatter_reduce(
            0, owner[:, None].expand_as(windows), windows, "amax"
        )

    def predict(self, texts, batch_size=32):
        self.model.eval()
        order = np.argsort([len(t) for t in texts])
        output = np.zeros((len(texts), len(LABELS)))

        with self.torch.inference_mode():
            for i in range(0, len(order), batch_size):
                rows = order[i:i + batch_size]
                scores = self.scores([texts[r] for r in rows])
                output[rows] = scores.sigmoid().cpu().numpy()

        return output

    def fit(self, texts, truth, lr, planned_epochs, stop_epoch, seed,
            batch_size=16, after_epoch=None):
        """Learning rate falls over planned_epochs; training ends at stop_epoch."""

        from transformers import get_linear_schedule_with_warmup

        torch = self.torch
        truth = torch.tensor(truth, dtype=torch.float32, device=self.device)
        steps = -(-len(texts) // batch_size) * planned_epochs
        optimizer = torch.optim.AdamW(
            self.model.parameters(), lr=lr, weight_decay=0.01
        )
        schedule = get_linear_schedule_with_warmup(optimizer, steps // 10, steps)
        scaler = torch.amp.GradScaler("cuda")
        order = random.Random(seed)

        for epoch in range(1, stop_epoch + 1):
            self.model.train()
            rows = list(range(len(texts)))
            order.shuffle(rows)

            for i in range(0, len(rows), batch_size):
                batch = rows[i:i + batch_size]
                loss = torch.nn.functional.binary_cross_entropy_with_logits(
                    self.scores([texts[r] for r in batch]), truth[batch]
                )
                scaler.scale(loss).backward()
                scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(self.model.parameters(), 1.0)
                scaler.step(optimizer)
                scaler.update()
                schedule.step()
                optimizer.zero_grad(set_to_none=True)

            if after_epoch:
                after_epoch(epoch)

        return self

    def save(self, folder):
        self.model.save_pretrained(folder)
        self.tokenizer.save_pretrained(folder)


def new_bert(seed):
    from transformers import set_seed

    set_seed(seed)
    return Bert()


# --- Local LLM ---------------------------------------------------------------

# Not "localhost": on Windows that adds about 2 seconds to every call.
OLLAMA = os.getenv("OLLAMA_CHAT_URL", "http://127.0.0.1:11434/api/chat")
FITS_ON_GPU = {"llama3.2:3b"}

SCHEMA = {
    "type": "object",
    "properties": {label: {"type": "boolean"} for label in LABELS},
    "required": LABELS,
}

DEFINITIONS = """You label segments of website privacy policies.
For each label, answer true only if the segment says the practice happens.

- location: the user's location is collected, used or shared, at any precision (GPS, city, ZIP code).
- cookies: cookies, web beacons, pixels or similar trackers are used.
- device_information: IP address, device IDs, browser, operating system or other computer details are collected, used or shared.
- payment_information: credit card, bank, billing or other financial information is collected, used or shared.
- analytics: information is used for analytics, research, or understanding and improving the site.
- third_party_sharing: another company (partner, advertiser, service provider, affiliate, authority) receives or collects user information.
"""

STRICT = """
Rules:
- Statements that something is NOT collected or shared are false for that label.
- A word merely appearing is not enough: headings, definitions, contact details and instructions are false.
- Many segments have no label at all. Then every value is false.
"""

ASK = "\nReply with JSON only."


def llm_messages(text, strict, examples):
    system = DEFINITIONS + (STRICT if strict else "") + ASK
    messages = [{"role": "system", "content": system}]

    for example in examples:
        messages += [
            {"role": "user", "content": "Segment:\n" + example.text},
            {"role": "assistant", "content": json.dumps(
                {label: label in example.labels for label in LABELS}
            )},
        ]

    return messages + [{"role": "user", "content": "Segment:\n" + text}]


def parse_reply(reply):
    """List of 6 booleans, or None if the reply is not the agreed JSON."""

    try:
        answer = json.loads(reply)
        values = [answer[label] for label in LABELS]
    except (ValueError, KeyError, TypeError):
        return None

    return values if all(isinstance(v, bool) for v in values) else None


def ask_llm(model, text, strict, examples):
    import requests

    options = {"temperature": 0, "seed": 42, "num_ctx": 4096, "num_predict": 150}
    if model in FITS_ON_GPU:
        options["num_gpu"] = 99  # all layers

    response = requests.post(OLLAMA, timeout=300, json={
        "model": model,
        "messages": llm_messages(text, strict, examples),
        "format": SCHEMA,
        "stream": False,
        "keep_alive": "10m",
        "options": options,
    })
    response.raise_for_status()
    return parse_reply(response.json()["message"]["content"])
