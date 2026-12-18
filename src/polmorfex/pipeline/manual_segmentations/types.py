"""Type aliases of the ``manual_segmentations`` step."""

# A word to its morphs and the analysis that gave them.
type Heuristic = dict[str, list[tuple[str, str]]]
