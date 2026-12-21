"""Type aliases shared by the core packages."""

type Pair = tuple[str, str]
# Original groups of the lemmas of a word's analyses, their metadata
# mask and the analysis tag (the ``inflection`` of an ``Entry``).
type Inflection = tuple[tuple[str, ...], int, str]
# A normalized lexical relation: the word, the other word and the
# relation name used by Stage 02.
type RelationKey = tuple[str, str, str]
# Cut positions in the word and in its base lemma. A position equal to
# the length of the string means no cut there.
type Split = tuple[int, int]
