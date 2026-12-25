"""Type aliases of the Stage 00c word adapters."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator

    from polmorfex.pipeline.lifted_tables.row import Row
    from polmorfex.pipeline.normalized_words.normalized import Normalized
    from polmorfex.readers import Entry

type Adapter = Callable[[Iterable[Row]], Iterator[Normalized]]
type RowAdapter = Callable[[Row], Iterator[Entry]]
