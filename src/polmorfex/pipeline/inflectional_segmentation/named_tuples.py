"""Named tuples of the ``inflectional_segmentation`` stage."""

from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from polmorfex.core.types import Pair
    from polmorfex.pipeline.types import MaskedPair, RichMeta


class IdentityForms(NamedTuple):
    """Identity forms read from ``identity_forms.tsv``."""

    pos: dict[str, str]
    sources: dict[tuple[str, ...], int]
    rich: dict[str, RichMeta]


class TaggedPairsWithMeta(NamedTuple):
    """Inflection pairs with sources, tags, and frequency meta."""

    pairs: list[MaskedPair]
    tags: dict[Pair, str]
    meta: dict[Pair, RichMeta]


class TaggedPairs(NamedTuple):
    """Inflection pairs with their sources and optional tags."""

    pairs: list[MaskedPair]
    tags: dict[Pair, str]
