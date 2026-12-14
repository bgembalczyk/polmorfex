from collections.abc import Sequence

import pandas as pd
from datashader import transfer_functions as transfer_functions

class Reduction: ...
class Aggregate: ...

class Canvas:
    def __init__(
        self,
        plot_width: int = ...,
        plot_height: int = ...,
        x_range: tuple[float, float] | None = None,
        y_range: tuple[float, float] | None = None,
    ) -> None: ...
    def line(
        self,
        source: pd.DataFrame,
        x: str | Sequence[str],
        y: str | Sequence[str],
        agg: Reduction | None = None,
        *,
        axis: int = ...,
    ) -> Aggregate: ...
    def points(
        self,
        source: pd.DataFrame,
        x: str,
        y: str,
        agg: Reduction | None = None,
    ) -> Aggregate: ...

def count_cat(column: str) -> Reduction: ...
