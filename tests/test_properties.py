"""Property-based tests for pure helpers (REF-270)."""

import json

from hypothesis import given, settings
from hypothesis import strategies as st

from polmorfex.core.io import escape, json_text, unescape
from polmorfex.core.morphology import canonical_word

# ``st.text()`` excludes surrogate code points, so every sample always
# survives the JSON round-trips below.
TEXT = st.text()


def json_values() -> st.SearchStrategy[object]:
    """Return a strategy of nested JSON-compatible values."""
    scalars: st.SearchStrategy[object] = (
        st.none()
        | st.booleans()
        | st.integers()
        | st.floats(allow_nan=False, allow_infinity=False)
        | TEXT
    )
    return st.recursive(
        scalars,
        lambda children: st.lists(children) | st.dictionaries(TEXT, children),
    )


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
