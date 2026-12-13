from collections.abc import Sequence

from holoviews import Element, Graph

def datashade(
    obj: Element,
    *,
    cmap: Sequence[str] | str | None = None,
    width: int = ...,
    height: int = ...,
    dynamic: bool = ...,
    min_alpha: int = ...,
    **params: object,
) -> Element: ...
def dynspread(
    obj: Element,
    *,
    threshold: float = ...,
    max_px: int = ...,
    dynamic: bool = ...,
    **params: object,
) -> Element: ...
def bundle_graph(
    graph: Graph,
    *,
    split: bool = ...,
    **params: object,
) -> Graph: ...
