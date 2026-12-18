"""Type aliases of the ``manual_segmentations`` step."""

# A word to its morphs, the analysis that gave them, and whether a
# public sample may show it.
type Heuristic = dict[str, list[tuple[str, str, bool]]]
