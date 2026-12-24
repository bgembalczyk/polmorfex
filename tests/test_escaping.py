"""Tests for TSV cell escaping in ``polmorfex.core.io`` (REF-263)."""

from polmorfex.core.io import escape, unescape

STRINGS = (
    "",
    "plain",
    'quote"inside',
    "back\\slash",
    "tab\tseparated",
    "line\nbreak",
    "carriage\rreturn",
    "\x00\x01\x1f",
    "zażółć gęślą jaźń",
    "emoji 😀🚀",
    'mixed "quote\\and\tcontrol\x01end',
)


def test_escape_round_trip() -> None:
    """``unescape`` undoes ``escape`` for every test string."""
    for value in STRINGS:
        assert unescape(escape(value)) == value, value


def test_escape_quotes_and_control_characters() -> None:
    """Quotes, backslash and control characters become JSON escapes."""
    assert escape('a"b\\c') == 'a\\"b\\\\c'
    assert escape("a\tb\nc") == "a\\tb\\nc"
    assert escape("\x00\x1f") == "\\u0000\\u001f"


def test_escape_keeps_plain_text_unchanged() -> None:
    """Plain text, Polish letters and emoji stay as they are."""
    for value in ("plain", "zażółć gęślą jaźń", "emoji 😀🚀"):
        assert escape(value) == value, value
