"""Property-based tests for pure helpers (REF-270)."""

import json

from hypothesis import given, settings

from polmorfex.core.io import escape, json_text, unescape
from polmorfex.core.morphology import canonical_word
from tests.helpers import TEXT, json_values


@settings(derandomize=True)
@given(value=TEXT)
def test_escape_unescape_round_trip(value: str) -> None:
    """``unescape`` undoes ``escape`` for every text."""
    assert unescape(escape(value)) == value


@settings(derandomize=True)
@given(value=TEXT)
def test_canonical_word_is_idempotent(value: str) -> None:
    """Applying ``canonical_word`` twice changes nothing."""
    once = canonical_word(value)
    assert canonical_word(once) == once


@settings(derandomize=True)
@given(value=json_values())
def test_json_text_round_trip(value: object) -> None:
    """``json_text`` emits JSON that ``json.loads`` reads back."""
    assert json.loads(json_text(value)) == value
