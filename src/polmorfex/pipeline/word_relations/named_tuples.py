"""Named tuples of the ``word_relations`` stage."""

from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from polmorfex.core.filters import RemovedRule
    from polmorfex.core.types import Pair
    from polmorfex.pipeline.relation_tables import PairAnnotations
    from polmorfex.pipeline.relations import Relations
    from polmorfex.pipeline.types import Derivations


class CollectedInflections(NamedTuple):
    """Inflection pairs gathered from the workers or the spills."""

    kept: dict[Pair, int]
    meta: dict[Pair, int]
    annotations: PairAnnotations
    rejected: dict[Pair, int]


class SplitAbbreviations(NamedTuple):
    """Regular pairs split off from abbreviation-only ones."""

    regular: dict[Pair, int]
    abbreviations: list[tuple[Pair, int]]


class FilteredInflections(NamedTuple):
    """Inflection pairs that survive the filters, with the removals."""

    kept: dict[Pair, int]
    removed: list[RemovedRule[Pair]]


class MorphyNetDerivations(NamedTuple):
    """Kept and rejected pairs parsed from MorphyNet rows."""

    kept: Derivations
    rejected: dict[Pair, int]


class LoadedDerivations(NamedTuple):
    """Derivations with the WFN links that were set aside."""

    kept: Derivations
    rejected: dict[Pair, int]
    deferred_wfn_links: list[tuple[Pair, str]]


class UnifiedScanResult(NamedTuple):
    """All the Stage 02 outputs of a single unified scan."""

    relations: Relations
    inflections: CollectedInflections
    derivations: LoadedDerivations
