"""Type aliases of the Stage 00b lifted tables."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from polmorfex.pipeline.lifted_tables.row import Row

type Splitter = Callable[[Mapping[str, str]], Row]
