"""Shared hypothesis strategies for the test suite (REF-396)."""

from hypothesis import strategies as st

from tests.helpers.constants import TEXT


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
