"""Type aliases of the ``compound_detection`` stage."""

# A chain of stems and interfixes inside a compound word.
type Chain = tuple[int, int, tuple[str, ...]]  # start, end, parts
