"""Type aliases shared by the core packages."""

type Pair = tuple[str, str]
# Cut positions in the word and in its base lemma. A position equal to
# the length of the string means no cut there.
type Split = tuple[int, int]
