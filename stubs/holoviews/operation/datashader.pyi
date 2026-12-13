from collections.abc import Mapping, Sequence

from holoviews import Element, Graph

def datashade(
    obj: Element,
    *,
    aggregator: object = ...,
    cmap: Sequence[str] | str | None = None,
    color_key: Mapping[str, str] | Sequence[str] | None = None,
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
