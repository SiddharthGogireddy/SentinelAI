# Stricter rules for camera, microphone, contacts, photos, storage and clipboard

Checked on 28 December 2026. The trained model does not cover these six labels, so the app uses rules for them. The old rules matched single words such as "copy", "video" and "files". The new ones, in [access_rules.py](../../backend/services/access_rules.py), look for access to the user's device or data.

**Storage and clipboard were removed from the app after this check**, so it now covers 10 risk types:

- **Storage** missed 17 of 19 real passages.
- **Clipboard** had no real example in any policy, so its rule could not be tested.

They stay in the tables below as a record.

## Result

**The new rules give far fewer false alarms, but they also miss more.**

| | Old rules | New rules |
|---|---|---|
| Correct matches, 92 training companies | 28 of 210 (13%) | 32 of 33 (97%) |
| Correct matches, 5 closed policies | 42 of 78 (54%) | 21 of 26 (81%) |
| Real passages found, 5 closed policies | 42 of 66 (64%) | 21 of 66 (32%) |

The closed policies are the fairer test. The training companies were also used to write the rules.

### Correct and wrong matches

| Label | Training, old | Training, new | Closed, old | Closed, new |
|---|---|---|---|---|
| Camera | 0 correct, 38 wrong | no matches | 8 correct, 11 wrong | 3 correct, 1 wrong |
| Microphone | 0 correct, 3 wrong | no matches | 3 correct, 3 wrong | 5 correct, 1 wrong |
| Contacts | 11 correct, 7 wrong | 10 correct, 1 wrong | 6 correct, 7 wrong | 5 correct, 2 wrong |
| Photos | 14 correct, 15 wrong | 20 correct, 0 wrong | 8 correct, 3 wrong | 6 correct, 1 wrong |
| Storage | 3 correct, 104 wrong | 2 correct, 0 wrong | 17 correct, 9 wrong | 2 correct, 0 wrong |
| Clipboard | 0 correct, 15 wrong | no matches | 0 correct, 3 wrong | no matches |

### Real passages found in the closed policies

| Label | Real passages | Old rules found | New rules found |
|---|---|---|---|
| Camera | 11 | 8 | 3 |
| Microphone | 11 | 3 | 5 |
| Contacts | 8 | 6 | 5 |
| Photos | 17 | 8 | 6 |
| Storage | 19 | 17 | 2 |
| Clipboard | 0 | 0 | 0 |

### The four labels the app still uses

Camera, microphone, contacts and photos together, on the 5 closed policies:

| | Old rules | New rules |
|---|---|---|
| Correct matches | 25 of 49 (51%) | 19 of 24 (79%) |
| Real passages found | 25 of 47 (53%) | 19 of 47 (40%) |

## Can each label be trusted?

- **Contacts and photos:** a finding is usually right. Photos are often missed.
- **Microphone:** a finding is usually right, but about half are missed.
- **Camera:** 3 of 4 findings were right, but 8 of 11 passages were missed, all in Zoom's policy.
- **Storage: no.** It missed 17 of 19 passages. Policies list "messages, media and files" in many ways that the rules do not cover.
- **Clipboard: unproven.** None of the policies describe clipboard access, so the rule has never been tested on a real example.

## What was missed or wrong

- **Lists of content:** "messages, photos, videos and documents", without "your" or "you upload".
- **Meeting content:** "audio, video, files", and features that read the position of your face.
- **Wrong matches:** who can see your profile ("your contacts"), and the microphone or camera model listed as device information.

## Method

- **Correct** means the passage says the app or service can use or receive that thing from the user: their camera or video calls, microphone or voice, contact list, or photos or files they give it. Unclear cases count as wrong.
- **One match** is one label on one clause, which is one card in the app.
- **Policies:** ten were downloaded with the app's own URL loader. Candidates that did not load were skipped. Within each type (messaging, video, photo), half were picked at random (seed 42) for writing the rules, before any were read.
- **Order:** the rules and their tests were finished before the closed policies were opened, and the rules for the four remaining labels have not changed since. SHA-256 of the tested `access_rules.py`, which still had storage and clipboard (LF line endings): `198f9d00231cb52ef208b221b66c541d6f4d7c3215d8cd86a986281358fb65b8`.
- **Missed passages** were found by reading every sentence of the closed policies that contains a related word (such as call, face, media, image or document), not only the words in the rules.
- **Reuse:** the closed policies have now been read, so they can't be used to test future changes to the rules.
- The 23 locked OPP-115 test companies were not used.

| Policy | Used for | Start of the text's SHA-256 |
|---|---|---|
| [WhatsApp](https://www.whatsapp.com/legal/privacy-policy) | writing | 19d3976108cc |
| [Threema](https://threema.com/en/privacy-policy) | writing | ac77258affe9 |
| [Marco Polo](https://www.marcopolo.me/privacy-policy/) | writing | d6e7dbb53215 |
| [Snapchat](https://values.snap.com/privacy/privacy-policy) | writing | 5eb1e664a237 |
| [Picsart](https://picsart.com/privacy-policy/) | writing | ab642397461c |
| [Telegram](https://telegram.org/privacy) | closed | dd8dd7d1e8ec |
| [LINE](https://terms.line.me/line_rules?lang=en) | closed | 978e27be3239 |
| [Zoom](https://www.zoom.com/en/trust/privacy/privacy-statement/) | closed | 92869e74969d |
| [Canva](https://www.canva.com/policies/privacy-policy/) | closed | 8dcfee5a6991 |
| [Photoroom](https://www.photoroom.com/legal/privacy-policy) | closed | 4077206349a3 |

The policy texts are not in this repository.

## Limits

- **The counts were made before a fix to the URL loader.** It garbled apostrophes and other special characters on pages that declare their encoding only in the page itself, which affected the LINE and Photoroom texts. The counts were not redone.
- One reader (Claude, an AI assistant) wrote the rules and judged every match. Nobody checked the verdicts, and the reader knew which rules made each match.
- Claude may have seen older versions of these policies in its training data.
- Five policies are few, and Zoom and Telegram supply most of the real passages.
- Threema's page covers only its website, and WhatsApp's does not describe camera or microphone access, so the rules were written from fewer examples than planned.
