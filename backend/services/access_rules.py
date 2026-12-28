"""
Rules for the four risks the trained model does not cover: camera, microphone,
contacts and photos.

They look for access to the user's device or data ("your contacts", "photos
you upload"), not single common words. The older rules in label_suggester.py
flagged "video reviews" and "voice your concerns". That file stays as it is,
because the evaluation was run with it.

The results, and why storage and clipboard were removed, are in
ai/evaluation/ACCESS_RULES.md. The policies in that check have been used, so
test any change to these rules on new ones.
"""

import re

from backend.annotation.label_suggester import SEGMENT, is_negated

# Up to about ten words, within one sentence.
GAP = r"[^.;:!?]{0,60}?"

# "video, voice and text messages"
MESSAGE_TYPES = r"(?:,? (?:and |or )?(?:video|voice|audio|photo|picture|text|note))*"

# Tracking pixels are often described as "tiny graphic images".
IMAGES = (
    r"(?<!graphic )(?<!electronic )(?<!tiny )(?<!small )(?<!transparent )"
    r"(?<!html )(?<!pixel )(?<!invisible )(?:photo(?:graph)?s?|pictures?|images?)"
    r"(?! id(?:entification)?\b)"
)

HARDWARE = r"(?:mobile |smart)?(?:device|phone|computer|tablet)"
DEVICE = rf"(?:{HARDWARE}(?:'s|s'?)? )"

ACCESS_RULES = {
    "camera": [
        r"(?<!security )(?<!surveillance )(?<!cctv )camera(?! (?:roll|system|footage))",
        r"your " + DEVICE + r"?cameras",
        r"video[- ]?(?:call|chat|conferenc|meeting)(?:s|es|e|ing)?",
        r"video" + MESSAGE_TYPES + r" messages?",
        r"videos? (?:that )?you (?:record|take|capture|film)",
    ],
    "microphone": [
        r"microphones?",
        r"(?:voice|audio)[- ]?(?:call|chat|message|recording|note|memo|command)(?:s|ing)?",
        r"(?:voice|audio)(?:,? (?:and|or|and/or) video)? (?:call|chat|meeting|recording)s?",
        r"(?:voice|audio)" + MESSAGE_TYPES + r" messages?",
        r"your voice(?! heard)",
        r"voice ?prints?",
    ],
    "contacts": [
        # Not "share your location with your contacts".
        r"(?<!with )(?<!one of )your " + DEVICE + r"?contacts",
        r"contacts list|contact lists|contacts? books?",
        r"(?:your|their|user's) " + DEVICE + r"?contact list",
        r"list of contacts",
        r"(?:address|phone) ?books?",
        r"contacts (?:stored |saved )?(?:on|in|from) your",
        r"contacts \((?:as )?stored (?:on|in) your",
        r"(?:access|upload|sync|import)(?:s|ing)? (?:[\w']+ ){0,7}contacts",
        r"contacts? (?:upload|sync|import)(?:s|ing|er)?",
        r"contact information (?:as )?stored on your",
    ],
    "photos": [
        r"(?:photo|picture|image) (?:library|libraries|gallery|galleries|albums?)",
        r"camera roll",
        r"your " + DEVICE + r"?(?:own |personal |profile )?" + IMAGES,
        r"camera(?:,| and| or)* photos",
        r"(?<!we )(?<!we may )(?:upload|submit|post|import|take|add|provide)(?:s|ing)? "
        + GAP + IMAGES,
        r"(?:collect|access)(?:s|ing)? " + GAP + IMAGES,
        IMAGES + r"[^.;:!?]{0,40}? (?:you|users) "
        r"(?:may |can |choose to )?(?:upload|submit|post|share|provide|send|edit)",
        IMAGES + r" (?:that )?you (?:may |can )?(?:take|capture)",
        r"content " + GAP + r"you " + GAP + r"(?:including|such as|like) " + GAP + IMAGES,
        IMAGES + r" (?:(?:and|or) videos?(?: footage)? )?of you",
        IMAGES + r" (?:posted|uploaded|submitted|shared|provided) by (?:you|users)",
    ],
}

PATTERNS = {
    label: re.compile("|".join(rf"\b(?:{rule})\b" for rule in rules))
    for label, rules in ACCESS_RULES.items()
}


def matched_access(label: str, text: str) -> str | None:
    """The first words in `text` that describe `label` and are not negated."""

    for segment in SEGMENT.split(text.lower().replace("\u2019", "'")):
        for match in PATTERNS[label].finditer(segment):
            if not is_negated(segment, match.start()):
                return match.group()

    return None
