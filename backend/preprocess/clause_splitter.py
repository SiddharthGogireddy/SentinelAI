import re


def is_heading(text: str) -> bool:
    text = text.strip()

    if not text:
        return True

    # Remove trailing colon or period
    cleaned = text.rstrip(".:")

    words = cleaned.split()

    # Headings are usually short
    if len(words) <= 5:

        # They usually don't contain commas
        if "," not in cleaned:

            # They usually don't begin like sentences
            sentence_starters = (
                "We",
                "You",
                "Your",
                "Our",
                "This",
                "These",
                "Those",
                "If",
                "For",
                "When",
                "While",
                "Because",
                "Since",
                "To"
            )

            if not cleaned.startswith(sentence_starters):
                return True

    return False


# "- item", "\u2022 item", "(a) item", "3. item"
BULLET = re.compile(
    r"(?:[-*\u2013\u2022\u25cf\u25aa\u25e6\u2023\u00b7\uf0b7]|\(?(?:\d{1,2}|[a-z])[.)])(?=\s|$)"
)
BULLET_ONLY = re.compile(BULLET.pattern + r"\s*$")

# Short list items ("Email address") mean little without their introduction,
# so they stay together with it, up to about this many words.
SHORT_ITEM_WORDS = 12
MAX_LIST_WORDS = 130


def continues(previous: str, line: str, width: int, wrapped: bool) -> bool:
    """True if `line` is the rest of the sentence or paragraph in `previous`."""

    if BULLET_ONLY.match(previous):
        return True

    if BULLET.match(line):
        return False

    if line[0].islower() and previous[-1] not in ".!?:;":
        return True

    # The line was broken because its next word did not fit.
    return wrapped and len(previous) + 1 + len(line.split()[0]) >= 0.85 * width


def split_paragraphs(text: str) -> list[str]:
    """
    Paragraphs, headings and list items, with wrapped lines joined again.

    Web pages have one paragraph per line; PDFs and emails wrap their lines.
    """

    paragraphs = []

    for block in re.split(r"\n\s*\n", text):

        lines = [" ".join(line.split()) for line in block.split("\n")]
        lines = [line for line in lines if line]

        if not lines:
            continue

        width = max(map(len, lines))
        wrapped = width <= 140 and any(
            a[-1] not in ".!?:;" and b[0].islower()
            for a, b in zip(lines, lines[1:])
        )
        current = [lines[0]]

        # PDFs sometimes put a gap in the middle of a sentence.
        if paragraphs and lines[0][0].islower() and continues(
            paragraphs[-1], lines[0], width, wrapped=False
        ):
            current.insert(0, paragraphs.pop())

        for line in lines[1:]:
            if continues(current[-1], line, width, wrapped):
                current.append(line)
            else:
                paragraphs.append(" ".join(current))
                current = [line]

        paragraphs.append(" ".join(current))

    return paragraphs


def group_list(items: list[str], introduction: str | None) -> list[str]:
    """Clauses for one list, and the "We collect:" line before it, if any."""

    lengths = sorted(len(item.split()) for item in items)
    parts = ([introduction] if introduction else []) + items

    if lengths[len(lengths) // 2] > SHORT_ITEM_WORDS:
        # Each item stands alone; "Be aware:" on its own says nothing.
        return items if introduction and is_heading(introduction) else parts

    clauses = [parts[0]]

    for part in parts[1:]:
        if len(clauses[-1].split()) + len(part.split()) <= MAX_LIST_WORDS:
            clauses[-1] += "\n" + part
        else:
            clauses.append(part)

    return clauses


def split_into_clauses(text: str) -> list[str]:
    """
    Splits a privacy policy into meaningful clauses.
    """

    paragraphs = split_paragraphs(text.replace("\r\n", "\n"))
    clauses = []
    position = 0

    while position < len(paragraphs):

        introduction = None

        if (
            paragraphs[position].endswith(":")
            and position + 1 < len(paragraphs)
            and BULLET.match(paragraphs[position + 1])
        ):
            introduction = paragraphs[position]
            position += 1

        items = []

        while position < len(paragraphs) and BULLET.match(paragraphs[position]):
            items.append(paragraphs[position])
            position += 1

        if len(items) > 1 or (items and introduction):
            clauses.extend(group_list(items, introduction))
        elif items:
            # A lone "1. Introduction" is a heading, not a list.
            if not is_heading(BULLET.sub("", items[0], count=1)):
                clauses.append(items[0])
        else:
            if not is_heading(paragraphs[position]):
                clauses.append(paragraphs[position])
            position += 1

    return clauses


ABBREVIATION = re.compile(r"(?:\b(?:e\.g|i\.e|etc|vs|no|inc|ltd|co|corp|u\.s|mr|ms|dr)|\b[a-z])\.$", re.I)
SENTENCE_END = re.compile(r"""\n+|(?<=[.!?])["'\u201d\u2019)]*\s+(?=["'\u201c\u2018(\u2022-]?\s*[A-Z0-9])""")


def split_into_sentences(clause: str) -> list[str]:
    """Sentences and list items of a clause, in their original wording."""

    sentences = []
    start = 0

    for match in SENTENCE_END.finditer(clause):

        if "\n" not in match.group() and ABBREVIATION.search(clause[start:match.start()]):
            continue

        sentences.append(clause[start:match.end()].strip())
        start = match.end()

    sentences.append(clause[start:].strip())

    return [sentence for sentence in sentences if sentence]
