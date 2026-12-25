"""Type aliases of the Stage 00c word adapters."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator

    from polmorfex.pipeline.normalized_words.normalized import Normalized
    from polmorfex.pipeline.types import Row

type Adapter = Callable[[Iterable[Row]], Iterator[Normalized]]
