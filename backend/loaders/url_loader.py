import codecs
import re

import requests
import trafilatura

BYTE_ORDER_MARKS = {
    codecs.BOM_UTF8: "utf-8-sig",
    codecs.BOM_UTF16_LE: "utf-16",
    codecs.BOM_UTF16_BE: "utf-16",
}
HEADER_CHARSET = re.compile(r"charset\s*=\s*[\"']?\s*([\w.:-]+)", re.I)
META_CHARSET = re.compile(rb"<meta\b[^>]*?charset\s*=\s*[\"']?\s*([\w.:-]+)", re.I)

# Browsers read pages that claim these as Windows-1252, which also has
# curly quotes.
READ_AS_WINDOWS_1252 = {"iso8859-1", "ascii"}


def decode_html(content: bytes, content_type: str = "") -> str:
    """
    Decode a page like a browser does: byte order mark, HTTP header, <meta>
    tag, then UTF-8. Encodings that are unknown or don't fit are skipped.
    """

    for mark, encoding in BYTE_ORDER_MARKS.items():
        if content.startswith(mark):
            return content.decode(encoding, errors="replace")

    header = HEADER_CHARSET.search(content_type)
    meta = META_CHARSET.search(content[:4096])
    declared = [
        header and header.group(1),
        meta and meta.group(1).decode("ascii", errors="ignore"),
    ]

    for name in [*filter(None, declared), "utf-8"]:
        try:
            encoding = codecs.lookup(name).name
            if encoding in READ_AS_WINDOWS_1252:
                encoding = "cp1252"
            return content.decode(encoding)
        except (LookupError, UnicodeError):
            continue

    return content.decode("cp1252", errors="replace")


def load_url(url: str) -> str:
    """
    Extract main content from a webpage.
    """

    response = requests.get(
        url,
        headers={
            "User-Agent": "Mozilla/5.0"
        },
        timeout=10
    )

    response.raise_for_status()

    downloaded = decode_html(
        response.content, response.headers.get("Content-Type", "")
    )

    extracted = trafilatura.extract(
        downloaded,
        include_comments=False,
        include_tables=False
    )

    return extracted or ""
