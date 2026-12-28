# SentinelAI

> **Understand before you accept.**

SentinelAI reads privacy policies and terms of service and shows the risky parts: what is collected, which clause says so, and why it matters. Paste text, enter a URL or upload a PDF.

It runs on your own computer. Policies are not sent to a cloud AI service.

<!-- Screenshot 1: the start page. Save as screenshots/start.png, then uncomment:
![SentinelAI start page](screenshots/start.png)
-->
*Screenshot 1: start page (to be added)*

## What it does

- **Finds 12 types of risk:** camera, microphone, location, contacts, photos, storage, clipboard, cookies, analytics, device information, payment information and third-party sharing.
- **Shows the evidence:** each finding has the exact clause, with the most relevant sentence highlighted.
- **Says how it was found:** a "Model" badge with the model's score, or a "Rule" badge with the matched keyword.
- **Marks up PDFs:** download your PDF with the risky clauses highlighted.
- **Explains findings:** a local LLM can explain any finding in plain English (optional, needs Ollama).

<!-- Screenshot 2: findings with a Model badge and a Rule badge. Save as screenshots/findings.png, then uncomment:
![Findings with model and rule badges](screenshots/findings.png)
-->
*Screenshot 2: findings with "Model" and "Rule" badges (to be added)*

<!-- Screenshot 3: a highlighted PDF. Save as screenshots/pdf.png, then uncomment:
![PDF with highlighted clauses](screenshots/pdf.png)
-->
*Screenshot 3: a highlighted PDF (to be added)*

## How it works

```text
Text, URL or PDF
      ↓
Split into paragraphs
      ↓
Trained model (6 labels) + keyword rules (6 labels)
      ↓
Risk levels, evidence and summary
      ↓
Optional explanation from a local LLM
```

| Found by | Risk types |
|---|---|
| Trained model (TF-IDF + logistic regression) | location, cookies, device information, payment information, analytics, third-party sharing |
| Keyword rules | camera, microphone, contacts, photos, storage, clipboard |

The model is not in this repository because of its training data's license. **Without it, the app still works:** keyword rules cover all 12 types, and the app shows a notice.

## Setup

You need Python 3.12 and Node.js 20.19 or newer. Commands are for Windows PowerShell; on macOS or Linux, use `source .venv/bin/activate` to activate the environment.

### 1. Backend

```powershell
git clone https://github.com/SiddharthGogireddy/SentinelAI.git
cd SentinelAI
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn backend.app:app --port 8000
```

### 2. Web app

In a second terminal, from the `SentinelAI` folder:

```powershell
cd frontend
npm install
npm run dev
```

Open the address it prints, usually http://localhost:5173.

### 3. Train the model (optional)

1. Read the [dataset terms](#dataset-and-license), then download `OPP-115_v1_0.zip` from [usableprivacy.org/data](https://usableprivacy.org/data).
2. Put the zip file in `ai/datasets/raw/`. Don't unzip it.
3. From the `SentinelAI` folder, with the environment active, run:

```powershell
python -m ai.train_model
```

This usually takes less than a minute. Restart the backend to use the model.

Keep `scikit-learn` at the version in `requirements.txt`. A model trained with another version is not loaded, and the app falls back to the rules.

### 4. AI explanations (optional)

Install [Ollama](https://ollama.com), then run:

```powershell
ollama pull llama3:8b
```

To use another model, set `OLLAMA_MODEL` before starting the backend.

### 5. Browser extension (experimental)

1. Open `chrome://extensions` or `edge://extensions` and turn on developer mode.
2. Choose **Load unpacked** and select the `extension` folder.
3. With the backend running, open a policy page and click **Analyze Current Page**.

For now, the extension only prints its results to the page's developer console (F12).

### Tests

```powershell
pip install pytest
python -m pytest
```

Tests that need the dataset or the trained model are skipped if those are missing.

## How well does it work?

Four methods were compared once on 717 segments from 23 companies that no model saw in training. The main score is macro-F1, the average F1 over the six labels above (1.0 is perfect).

| Method | Macro-F1 | 95% interval | Median time per clause |
|---|---|---|---|
| Keyword rules | 0.521 | 0.445–0.577 | 0.3 ms |
| **TF-IDF + logistic regression (used here)** | **0.766** | 0.698–0.827 | 4.0 ms |
| DistilBERT | 0.794 | 0.734–0.853 | 10.7 ms (GPU), 55.6 ms (CPU) |
| llama3.2:3b, prompt not tuned | 0.521 | 0.460–0.587 | 632 ms (GPU) |

DistilBERT's lead over TF-IDF was too small to be sure of, so the simpler and faster model was chosen, by a rule set before the test. The [full report](ai/evaluation/REPORT.md) has scores per label, the method and 20 example mistakes.

**These scores are for the frozen model on OPP-115 paragraphs, not for the finished app.** The app has no test score of its own.

### Limits

- **"We do not share" is often misread.** In cross-validation, the model wrongly flagged 27 of 55 segments that say data is not shared. The app adds a note to some of these clauses but still flags them.
- **It misses things.** No finding does not mean no risk. This is not legal advice.
- **The model score is not a probability.** Use it only to compare findings of the same type.
- **The training data is old.** It covers US website policies from around 2015, so results may differ for newer policies and mobile apps.
- **The rules were not written for the dataset's definitions.** Part of their lower score comes from that.
- **Six risk types have no accuracy score.** The dataset has no matching labels for the ones found by rules.
- **PDFs:** a paragraph that continues on the next page is split in two. Scanned PDFs are not supported.

## Dataset and license

The model is trained on the OPP-115 corpus, which is available for research, teaching and scholarship only, in the spirit of a Creative Commons Attribution-NonCommercial license. **SentinelAI is a non-commercial portfolio project.** The dataset, files derived from it and the trained model are not included here. Check the terms before you use them for anything else.

> Shomir Wilson, Florian Schaub, Aswarth Abhilash Dara, Frederick Liu, Sushain Cherivirala, Pedro Giovanni Leon, Mads Schaarup Andersen, Sebastian Zimmeck, Kanthashree Mysore Sathyendra, N. Cameron Russell, Thomas B. Norton, Eduard Hovy, Joel Reidenberg and Norman Sadeh. "The creation and analysis of a website privacy policy corpus." *Proceedings of the 54th Annual Meeting of the Association for Computational Linguistics (ACL)*, Berlin, Germany, August 2016.

## Project structure

```text
backend/      FastAPI app: loaders, clause splitting, detection, risk levels
frontend/     React web app
extension/    Browser extension (experimental)
ai/           Dataset tools, evaluation and model training
tests/        Automated tests
docs/         Project log and API notes
```

**Built with:** FastAPI, scikit-learn, PyMuPDF, trafilatura, React, Vite, Tailwind CSS and Ollama.

## Next steps

- Show results inside the browser extension
- Handle "we do not share" statements better
- Test the finished app on newly labeled policies
