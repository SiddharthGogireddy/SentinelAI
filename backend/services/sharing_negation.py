import re

from backend.annotation.label_suggester import SEGMENT, is_negated

SHARING_WORD = re.compile(
    r"\b(?:shar(?:e|es|ed|ing)|s(?:ell|ells|old|elling)|rent(?:s|ed|ing)?"
    r"|leas(?:e|es|ed|ing)|trad(?:e|es|ed|ing)|disclos(?:e|es|ed|ing|ure|ures)"
    r"|transfer(?:s|red|ring)?|distribut(?:e|es|ed|ing)|releas(?:e|es|ed|ing)"
    r"|provid(?:e|es|ed|ing)|giv(?:e|es|en|ing))\b"
)


def sharing_is_denied(clause: str) -> bool:
    """
    True if the clause mentions sharing and every mention is negated.

    Uses the same negation check as the rules, so "we do not share data
    without your consent" and "we do not sell data, but we share it" are
    not denials.
    """

    segments = SEGMENT.split(clause.lower().replace("\u2019", "'"))

    mentions = [
        is_negated(segment, match.start())
        for segment in segments
        for match in SHARING_WORD.finditer(segment)
    ]

    return bool(mentions) and all(mentions)
