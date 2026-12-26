"""Shared constants for the test suite (REF-396)."""

from hypothesis import strategies as st

# ``st.text()`` excludes surrogate code points, so every sample always
# survives JSON round-trips in the tests using it.
TEXT = st.text()
