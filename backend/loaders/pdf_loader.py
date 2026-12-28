import re
from collections import Counter
from io import BytesIO

import fitz
from pypdf import PdfReader

from backend.preprocess.clause_splitter import split_into_clauses


TEXT_FLAGS = fitz.TEXTFLAGS_BLOCKS | fitz.TEXT_DEHYPHENATE


def read_blocks(document) -> list[list[str]]:
    """
    Text blocks of each page, without headers and footers that repeat
    on at least half of the pages.
    """

    pages = [
        [block[4] for block in page.get_text("blocks", flags=TEXT_FLAGS)
         if block[6] == 0]
        for page in document
    ]

    def without_numbers(block):
        return " ".join(re.sub(r"\d+", "", block).split())

    repeats = Counter(
        key for page in pages for key in {without_numbers(b) for b in page}
    )
    limit = max(3, len(pages) / 2)

    return [
        [b for b in page if repeats[without_numbers(b)] < limit] for page in pages
    ]


async def extract_pdf_clauses(file):
    """
    Extract clauses and their page numbers from an uploaded PDF.
    """

    contents = await file.read()

    with fitz.open(stream=contents, filetype="pdf") as document:
        pages = read_blocks(document)

    clauses_with_pages = []

    for page_number, blocks in enumerate(pages, start=1):

        for clause in split_into_clauses("\n\n".join(blocks)):
            clauses_with_pages.append({
                "clause": clause,
                "page": page_number
            })

    return clauses_with_pages


async def extract_pdf_text(file) -> str:
    """
    Extract plain text from an uploaded PDF.
    """

    contents = await file.read()

    pdf_stream = BytesIO(contents)

    reader = PdfReader(pdf_stream)

    text = ""

    for page in reader.pages:

        page_text = page.extract_text()

        if page_text:
            text += page_text + "\n"

    return text