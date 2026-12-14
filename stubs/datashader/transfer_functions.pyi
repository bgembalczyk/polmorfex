from collections.abc import Mapping, Sequence

import numpy as np
from datashader import Aggregate
from numpy.typing import NDArray

class Image:
    data: NDArray[np.uint32]
    shape: tuple[int, int]

def shade(
    agg: Aggregate,
    *,
    color_key: Mapping[str, str] | Sequence[str] | None = None,
    min_alpha: int = ...,
) -> Image: ...
def spread(
    img: Image,
    *,
    px: int = ...,
) -> Image: ...
def stack(*imgs: Image) -> Image: ...
def set_background(img: Image, color: str) -> Image: ...
