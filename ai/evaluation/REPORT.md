# Detecting privacy risks: rules, TF-IDF, DistilBERT and a local LLM

**Result: TF-IDF + logistic regression is the pick.** It scores a macro-F1 of 0.77, against 0.52 for SentinelAI's current rules, and takes about 4 ms per clause. DistilBERT scores slightly higher (0.79), but not clearly enough to justify a slower model under the rule agreed before the test. No model has been connected to the app.

## Results

717 segments from 23 companies that no model saw in training. Each method was run once, with settings frozen beforehand in [frozen.json](frozen.json).

| Method | Macro-F1 | 95% interval | Median time per clause |
|---|---|---|---|
| Current rules | 0.521 | 0.445–0.577 | 0.3 ms (CPU) |
| **TF-IDF + logistic regression** | **0.766** | 0.698–0.827 | 4.0 ms (CPU) |
| DistilBERT | 0.794 | 0.734–0.853 | 10.7 ms (GPU), 55.6 ms (CPU) |
| llama3.2:3b, prompt not tuned | 0.521 | 0.460–0.587 | 632 ms (GPU) |

Macro-F1 is the plain average of F1 over the six labels. Intervals come from 10,000 resamples of the test companies.

### How the pick was made

The rule, fixed before the test: start with the simplest model, and move to a slower one only if the 95% interval of its macro-F1 gain is above zero.

| Step | Gain in macro-F1 | 95% interval | Switch? |
|---|---|---|---|
| Rules → TF-IDF | +0.245 | +0.171 to +0.328 | Yes |
| TF-IDF → DistilBERT | +0.028 | −0.013 to +0.066 | No |
| TF-IDF → llama3.2:3b | −0.245 | −0.306 to −0.188 | No |

This does not show that TF-IDF and DistilBERT are equally good. With 23 test companies, a gain this small cannot be told apart from chance.

### Precision, recall and F1 per label

| Label (test examples) | Method | Precision | Recall | F1 | F1 95% interval |
|---|---|---|---|---|---|
| `location` (22) | Rules | 0.62 | 0.59 | 0.60 | 0.30–0.77 |
| | TF-IDF | 0.65 | 0.68 | 0.67 | 0.47–0.76 |
| | DistilBERT | 0.78 | 0.64 | 0.70 | 0.44–0.84 |
| | llama3.2:3b | 0.24 | 0.95 | 0.38 | 0.21–0.54 |
| `cookies` (61) | Rules | 0.69 | 0.90 | 0.78 | 0.68–0.85 |
| | TF-IDF | 0.85 | 0.87 | 0.86 | 0.77–0.94 |
| | DistilBERT | 0.89 | 0.97 | 0.93 | 0.87–0.98 |
| | llama3.2:3b | 0.32 | 0.98 | 0.49 | 0.39–0.57 |
| `device_information` (46) | Rules | 0.38 | 0.89 | 0.53 | 0.39–0.67 |
| | TF-IDF | 0.83 | 0.76 | 0.80 | 0.73–0.87 |
| | DistilBERT | 0.85 | 0.85 | 0.85 | 0.77–0.93 |
| | llama3.2:3b | 0.26 | 0.91 | 0.41 | 0.31–0.51 |
| `payment_information` (24) | Rules | 0.48 | 0.96 | 0.64 | 0.50–0.75 |
| | TF-IDF | 0.76 | 0.79 | 0.78 | 0.58–1.00 |
| | DistilBERT | 0.58 | 0.88 | 0.70 | 0.57–0.90 |
| | llama3.2:3b | 0.42 | 1.00 | 0.59 | 0.49–0.68 |
| `analytics` (64) | Rules | 0.60 | 0.09 | 0.16 | 0.03–0.34 |
| | TF-IDF | 0.70 | 0.78 | 0.74 | 0.66–0.81 |
| | DistilBERT | 0.71 | 0.86 | 0.77 | 0.67–0.86 |
| | llama3.2:3b | 0.55 | 0.80 | 0.65 | 0.57–0.72 |
| `third_party_sharing` (144) | Rules | 0.55 | 0.33 | 0.41 | 0.36–0.48 |
| | TF-IDF | 0.71 | 0.81 | 0.76 | 0.69–0.81 |
| | DistilBERT | 0.76 | 0.88 | 0.81 | 0.76–0.86 |
| | llama3.2:3b | 0.45 | 0.94 | 0.61 | 0.55–0.66 |

- **Rules** miss most analytics and sharing, because policies rarely use the exact keywords. They over-flag device information, because words like "browser" and "device" appear everywhere.
- **llama3.2:3b** finds almost everything but over-flags heavily.
- **`location` and `payment_information`** have few test examples, so their intervals are wide.

## Data

[OPP-115](https://usableprivacy.org/data) has 115 website privacy policies, split into 3,792 segments and annotated by three law students each.

| SentinelAI label | OPP-115 annotation | Segments |
|---|---|---|
| `location` | Information type: Location | 109 |
| `cookies` | Cookies and tracking elements | 308 |
| `device_information` | IP address and device IDs, or Computer information | 217 |
| `payment_information` | Financial | 107 |
| `analytics` | Purpose: Analytics/Research | 327 |
| `third_party_sharing` | Third Party Sharing/Collection, except public or other-user visibility | 821 |

- **Agreement:** a label counts only if at least 2 of the 3 annotators marked that the company does it. "Does not" annotations never count towards a label.
- **Not covered:** `camera`, `microphone`, `clipboard`, `photos`, `storage` and `contacts` have no matching annotation and stay rule-based.
- **Split:** by company. Related companies and near-identical policies were kept on the same side.

## Method

- **Tuning** used 5-fold cross-validation over the other 92 companies. Settings and per-label cutoffs came from held-out predictions, and the final models were trained on all 92.
- **TF-IDF:** 32 settings compared; cross-validated macro-F1 0.757.
- **DistilBERT:** 3 learning rates, each checked after 1 to 6 epochs; cross-validated macro-F1 0.809. The seed-42 model was chosen for scoring in advance. All three seeds scored 0.794, 0.807 and 0.803 on the test set.
- **llama3.2:3b:** a fixed JSON format, temperature 0 and 8 examples from training companies. All 717 replies were valid.
- **Long segments:** DistilBERT cuts off **0** segments. The longest is 442 tokens, under its 512 limit. A 256-token limit would have cut 61 segments, 16 of them in the test set. Longer text would be read in overlapping windows.
- **Timing** is one clause at a time on a Ryzen 7 7735HS and an RTX 3050 Laptop GPU (4 GB). The DistilBERT CPU figure uses the first 200 test segments.

## Extra checks

- **Related test companies:** the test set includes two related families, of 4 and 2 companies. Resampling families instead of companies leads to the same pick (DistilBERT's gain: −0.008 to +0.072).
- **Clear-cut segments only:** without the 115 segments where a single annotator chose some label, scores are 0.527 (rules), 0.793 (TF-IDF), 0.833 (DistilBERT) and 0.530 (LLM).
- **"We do not share" statements:** of 17 such test segments, sharing was wrongly flagged in 2 by the rules, 5 by TF-IDF, 3 by DistilBERT and 3 by the LLM. TF-IDF is the weakest here, though 17 is a small sample.

## Limits

- **The rules were not written for these definitions.** For example, OPP-115 counts ZIP codes as location, web beacons as cookies, and general research as analytics. Part of the gap reflects definitions, not detection quality.
- **The LLM prompt was never tuned**, because tuning was stopped before any prompt was scored. This is one untuned prompt on one small model, not a verdict on LLMs.
- **DistilBERT may be under-tuned.** Its best setting was at the edge of the search range, and a planned longer run was stopped.
- **The policies are from US websites, collected around 2015.** Results may differ for current policies and mobile apps.
- **Segments are not exactly SentinelAI's clauses.** OPP-115's paragraphs were used as they are.

## 20 mistakes

Five wrong label decisions per method, drawn at random with a fixed seed. The reasons are a judgement from reading each segment. "Split vote" means one of the three annotators did choose the label.

| # | Method | Segment | Error | Text (shortened) | Likely reason |
|---|---|---|---|---|---|
| 1 | Rules | sheknows #3 | False `device_information` | "uniquely identifies your browser or device" | Keywords "browser" and "device" in a cookie explanation |
| 2 | Rules | reddit #27 | False `device_information` | "monitoring visitors IP addresses" | Arguably correct; split vote |
| 3 | Rules | military #6 | Missed `location` | "your ZIP code or postal code" | No keyword for ZIP codes; definition gap |
| 4 | Rules | freep #26 | False `third_party_sharing` | "governed by the relevant third party's Privacy Notice" | Keyword appears, but the text is about opting out |
| 5 | Rules | reddit #26 | False `device_information` | "Most browsers include an option to clear existing cookies" | "Browser" in an instruction |
| 6 | TF-IDF | stlouisfed #11 | Missed `third_party_sharing` | "a third-party contractor will use cookies" | Unusual wording; reads like a cookie clause |
| 7 | TF-IDF | honda #55 | False `third_party_sharing` | "share information that you view… with a friend" | The user shares a page, not the company sharing data |
| 8 | TF-IDF | reddit #50 | False `third_party_sharing` | "will not… share information with those services" | Negation: word counts miss the "not" |
| 9 | TF-IDF | kraftrecipes #13 | False `third_party_sharing` | "cookies, web beacons/pixel tags, log files" | Tracking words often occur alongside sharing |
| 10 | TF-IDF | military #35 | False `third_party_sharing` | "We also allow persistent third party cookies" | Arguably correct; third-party cookies are described |
| 11 | DistilBERT | reddit #30 | False `location` | "your general location… can be inferred" | Arguably correct; split vote |
| 12 | DistilBERT | sheknows #4 | Missed `device_information` | "information about you and your computer" | Vague mention in a long social-media clause |
| 13 | DistilBERT | reddit #15 | Missed `third_party_sharing` | "may be made available to third parties" | Probably read "cannot be linked back" as reassurance |
| 14 | DistilBERT | latinpost #14 | False `third_party_sharing` | "set and access their own Tracking Technologies" | Arguably correct; split vote |
| 15 | DistilBERT | acbj #9 | False `payment_information` | "credit card or other payment processing" | Payment is named as a service, not as data collected |
| 16 | LLM | voxmedia #6 | False `cookies` | "additional information about you when you visit" | Guessed cookies from general data collection |
| 17 | LLM | style #6 | False `payment_information` | "credit card or other payment processing" | Same passage as #15; split vote |
| 18 | LLM | reddit #11 | False `device_information` | "how all visitors browse the site" | Confused browsing activity with device details |
| 19 | LLM | reddit #10 | False `location` | "the type of device you are using" | Probably inferred location from the IP address |
| 20 | LLM | kraftrecipes #15 | False `cookies` | "stop accepting new cookies" | An opt-out instruction, which the prompt says to ignore |

At least three of the 20 (#2, #11 and #14) are cases where one annotator agreed with the model and the text supports it. Some "mistakes" are really disagreements about the label.

## License and citation

OPP-115 is available for research, teaching and scholarship only, in the spirit of a Creative Commons Attribution-NonCommercial license. This is a non-commercial portfolio project. The dataset, files derived from it and the trained models are not in this repository.

> Shomir Wilson, Florian Schaub, Aswarth Abhilash Dara, Frederick Liu, Sushain Cherivirala, Pedro Giovanni Leon, Mads Schaarup Andersen, Sebastian Zimmeck, Kanthashree Mysore Sathyendra, N. Cameron Russell, Thomas B. Norton, Eduard Hovy, Joel Reidenberg and Norman Sadeh. "The creation and analysis of a website privacy policy corpus." *Proceedings of the 54th Annual Meeting of the Association for Computational Linguistics (ACL)*, Berlin, Germany, August 2016.
