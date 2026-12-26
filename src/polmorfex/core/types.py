"""Types shared by the core packages."""

from typing import NamedTuple


class Inflection(NamedTuple):
    """The original groups of a word's analyses and their metadata.

    The lemmas as the source groups them, the ``InflectionMeta`` mask
    and the analysis tag (the ``inflection`` of an ``Entry``).
    """

    lemmas: tuple[str, ...]
    meta: int
    tag: str


# A normalized lexical relation: the word, the other word and the
# relation name used by Stage 02.
type RelationKey = tuple[str, str, str]
