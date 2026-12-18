"""Type aliases of the word-collection data structures."""

from collections import Counter, defaultdict

type Facts = defaultdict[str, set[tuple[str, str]]]
type Counts = Counter[tuple[str, str]]
type Removed = dict[str, list[tuple[str, str, str]]]
