"""Type aliases of the ``word_relations`` stage."""

from polmorfex.core.morphology import Pair

type WorkerOutput = tuple[
    int,
    dict[Pair, int],
    dict[Pair, int],
    dict[Pair, str],
    set[Pair],
]
