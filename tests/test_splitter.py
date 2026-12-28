import asyncio

import fitz
import pytest

from backend.loaders.pdf_loader import extract_pdf_clauses
from backend.preprocess.clause_splitter import (
    split_into_clauses, split_into_sentences,
)

FIRST = "We collect your location when you use our mobile application every day."
SECOND = "We share this information with our advertising partners and suppliers."


def pdf_clauses(pages):
    document = fitz.open()
    for texts in pages:
        page = document.new_page()
        for i, text in enumerate(texts):
            page.insert_textbox((50, 40 + 110 * i, 300, 145 + 110 * i), text)

    class Upload:
        async def read(self):
            return document.tobytes()

    return [(c["clause"], c["page"]) for c in asyncio.run(extract_pdf_clauses(Upload()))]


@pytest.mark.parametrize("gap", ["\n", "\n\n", "\r\n", "\n \n"])
def test_each_paragraph_is_a_clause(gap):
    assert split_into_clauses(FIRST + gap + SECOND) == [FIRST, SECOND]


def test_wrapped_lines_are_joined():
    text = (
        "We may share your personal information with selected service\n"
        "providers. These third parties must protect your information\n"
        "in accordance with this policy.\n"
        "You can contact us at any time to correct or update the details\n"
        "that we hold about you."
    )
    assert split_into_clauses(text) == [
        "We may share your personal information with selected service providers. "
        "These third parties must protect your information in accordance with "
        "this policy.",
        "You can contact us at any time to correct or update the details that we "
        "hold about you.",
    ]


def test_sentence_split_by_a_gap_is_joined():
    assert split_into_clauses("We share your data with\n\nour partners in Europe.") == [
        "We share your data with our partners in Europe."
    ]


def test_headings_are_dropped():
    text = f"Location Data\n{FIRST}\n2. Sharing\n{SECOND}"
    assert split_into_clauses(text) == [FIRST, SECOND]


@pytest.mark.parametrize("mark", ["-", "\u2022", "*", "\u2022\n"])
@pytest.mark.parametrize("gap", ["\n", "\n\n"])
def test_short_list_stays_with_its_introduction(mark, gap):
    items = [f"{mark} Email address", f"{mark} GPS location"]
    [clause] = split_into_clauses(gap.join(["We collect:", *items, FIRST]))[:-1]
    assert clause.split() == " ".join(["We collect:", *items]).split()


def test_long_list_items_are_separate_clauses():
    items = ["- " + FIRST + " " + SECOND, "- " + SECOND + " " + FIRST]
    assert split_into_clauses("\n".join(["Be aware:", *items])) == items


def test_very_long_short_item_list_is_cut():
    clauses = split_into_clauses("We collect:\n" + "\n".join(["- your email address"] * 100))
    assert len(clauses) > 1
    assert max(len(c.split()) for c in clauses) <= 130


def test_pdf_paragraphs_pages_and_repeated_footer():
    footer = "Example Company Privacy Policy version two page "
    clauses = pdf_clauses([
        [FIRST, SECOND, footer + "1"], [SECOND, footer + "2"], [FIRST, footer + "3"],
    ])
    assert clauses == [(FIRST, 1), (SECOND, 1), (SECOND, 2), (FIRST, 3)]


def test_sentences_keep_their_wording():
    text = 'We use partners, e.g. Acme Inc. for ads. "Cookies" are used.\n- GPS data'
    sentences = split_into_sentences(text)
    assert sentences == [
        "We use partners, e.g. Acme Inc. for ads.", '"Cookies" are used.', "- GPS data",
    ]
    assert all(s in text for s in sentences)
