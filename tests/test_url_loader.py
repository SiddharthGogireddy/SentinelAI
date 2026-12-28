import pytest
import requests

from backend.loaders import url_loader
from backend.loaders.url_loader import decode_html, load_url

SENTENCE = "We may access your device\u2019s camera \u2013 \u201conly\u201d if you agree."
META = '<meta charset="{}">'
OLD_META = '<meta http-equiv="Content-Type" content="text/html; charset={}">'


def page(encoding, meta=""):
    text = f"<html><head>{meta}<title>Privacy</title></head><body><article>"
    text += f"<h1>Privacy Policy</h1><p>{SENTENCE}</p>" + (
        "<p>This paragraph makes the page long enough to be read.</p>" * 5
    )
    return (text + "</article></body></html>").encode(encoding)


@pytest.mark.parametrize("content, content_type", [
    # UTF-8
    (page("utf-8"), "text/html; charset=utf-8"),
    (page("utf-8", META.format("utf-8")), "text/html"),
    (page("utf-8-sig"), "text/html"),
    # Windows-1252, also when it is called ISO-8859-1
    (page("cp1252"), "text/html; charset=windows-1252"),
    (page("cp1252"), 'text/html; charset="ISO-8859-1"'),
    (page("cp1252", META.format("windows-1252")), "text/html"),
    (page("cp1252", OLD_META.format("iso-8859-1")), "text/html"),
    # Not declared
    (page("utf-8"), "text/html"),
    (page("cp1252"), "text/html"),
    (page("utf-8"), ""),
    # Declared wrongly
    (page("cp1252"), "text/html; charset=utf-8"),
    (page("utf-8"), "text/html; charset=not-an-encoding"),
])
def test_load_url_keeps_apostrophes(monkeypatch, content, content_type):
    response = requests.Response()
    response.status_code = 200
    response._content = content
    response.headers["Content-Type"] = content_type
    monkeypatch.setattr(url_loader.requests, "get", lambda *a, **k: response)

    assert SENTENCE in load_url("https://example.com/privacy")


def test_header_comes_before_meta():
    content = page("utf-8", META.format("windows-1252"))
    assert SENTENCE in decode_html(content, "text/html; charset=utf-8")


def test_impossible_bytes_do_not_crash():
    assert decode_html(b"caf\xe9 \x81") == "caf\u00e9 \ufffd"
