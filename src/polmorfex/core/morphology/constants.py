"""Polish morphology constants and type aliases."""

import re

type Pair = tuple[str, str]
# Cut positions in the word and in its base lemma. A position equal to
# the length of the string means no cut there.
type Split = tuple[int, int]

POLISH_VOWELS = frozenset("aąeęioóuy")
MORPH_SEPARATOR = "+"
# Soft hyphens and zero-width characters make look-alike duplicates.
INVISIBLE = re.compile("[\u00ad\u200b-\u200f\ufe0f]")
# What a source glues to the end of a word, and a template it leaves.
GLUED = '?!…:;,)]}/("'
TEMPLATE = "{{"
# Joiners of the later tables (morphs, lists); no word may hold them.
RESERVED = frozenset({MORPH_SEPARATOR, "|"})
ZERO_ENDING = "0"
# The Polish interfixes; ``0`` is the empty one.
INTERFIXES = ("o", "i", "y", "u", "0")
O_INTERFIX = "o"
ORTHO_SEPARATORS = ("-", "'", "\u2019")
ADVERB_SUFFIXES = ("ie", "o")
