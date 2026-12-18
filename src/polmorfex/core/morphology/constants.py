"""Polish morphology constants and type aliases."""

type Pair = tuple[str, str]
# Cut positions in the word and in its base lemma. A position equal to
# the length of the string means no cut there.
type Split = tuple[int, int]

POLISH_VOWELS = frozenset("aąeęioóuy")
MORPH_SEPARATOR = "+"
EMPTY_CELL = "-"
ZERO_ENDING = "0"
# The Polish interfixes; ``0`` is the empty one.
INTERFIXES = ("o", "i", "y", "u", "0")
O_INTERFIX = "o"
ORTHO_SEPARATORS = ("-", "'", "\u2019")
ADVERB_SUFFIXES = ("ie", "o")
