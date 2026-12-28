import re

RULES = {
    "camera": ["camera", "video call", "video"],
    "microphone": ["microphone", "voice call", "voice"],
    "location": ["location", "gps", "nearby"],
    "contacts": ["contacts", "contact syncing", "address book"],
    "photos": ["photos", "gallery", "images"],
    "storage": ["files", "storage", "upload"],
    "clipboard": ["clipboard", "copy", "paste"],
    "cookies": ["cookies", "cookie"],
    "analytics": ["analytics", "usage statistics", "performance"],
    "device_information": [
        "device",
        "ip address",
        "browser",
        "operating system",
    ],
    "payment_information": [
        "payment",
        "billing",
        "credit card",
        "bank account",
    ],
    "third_party_sharing": [
        "third party",
        "advertising partners",
        "share information",
    ],
}

# "We do not access your camera" should not be flagged.
NEGATION = re.compile(
    r"\b(?:do not|don't|does not|doesn't|will not|won't|cannot|can't|never)\b(?!\s+only\b)"
)

# Words that cancel the negation: "we do not use your camera without consent"
# still means the camera can be used.
EXCEPTION = re.compile(r"\b(?:unless|except|without|until|other than)\b")

# "If you do not allow location access..." is a condition, not a promise.
CONDITION = re.compile(r"\b(?:if|when|where)\s+(?:you|we|they)\s*$")

SEGMENT = re.compile(r"[.;!?]\s+|\n+|,?\s*\b(?:but|however|although)\b")

PATTERNS = {
    label: re.compile(
        r"\b(?:" + "|".join(re.escape(k) for k in keywords) + r")(?:s|es)?\b"
    )
    for label, keywords in RULES.items()
}


def is_negated(segment: str, position: int) -> bool:
    """
    True if the keyword at `position` is something the policy says it won't do.
    """

    if EXCEPTION.search(segment):
        return False

    return any(
        not CONDITION.search(segment[:match.start()])
        for match in NEGATION.finditer(segment[:position])
    )


def suggest_labels(clause: str) -> list[str]:

    segments = SEGMENT.split(clause.lower().replace("\u2019", "'"))

    labels = []

    for label, pattern in PATTERNS.items():

        if any(
            not is_negated(segment, match.start())
            for segment in segments
            for match in pattern.finditer(segment)
        ):
            labels.append(label)

    return labels
