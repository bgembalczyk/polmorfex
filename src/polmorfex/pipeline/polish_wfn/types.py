"""Type aliases of the ``polish_wfn`` stage."""

from polmorfex.core.morphology import Pair
from polmorfex.pipeline.relation_partition import DerivMeta

type Derivations = dict[Pair, tuple[int, set[DerivMeta]]]
