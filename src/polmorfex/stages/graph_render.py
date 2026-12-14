"""Render a positioned graph as a Sigma.js page."""

from typing import TYPE_CHECKING, TypedDict, Unpack

from ipysigma import Sigma
from ipywidgets.embed import dependency_state, embed_minimal_html

if TYPE_CHECKING:
    from pathlib import Path

    import networkx as nx


_BG_DARK = "#0f172a"


_LABEL_LIGHT = "#f8fafc"


_FULLSCREEN_HEIGHT = "calc(100vh - 16px)"


_COORD_DECIMALS = 3


class _SigmaStyle(TypedDict, total=False):
    node_color: str
    node_color_palette: dict[str, str]
    node_size_range: tuple[float, float]
    edge_color_palette: dict[str, str]
    edge_size_range: tuple[float, float]
    edge_label: str


def _to_sigma_layout(
    layout: dict[str, tuple[float, float]],
) -> dict[str, dict[str, float]]:
    return {
        node: {"x": round(x, _COORD_DECIMALS), "y": round(y, _COORD_DECIMALS)}
        for node, (x, y) in layout.items()
    }


def render_sigma(
    nx_graph: nx.DiGraph[str],
    layout: dict[str, tuple[float, float]],
    out_path: Path,
    title: str,
    focus_words: tuple[str, ...],
    **style: Unpack[_SigmaStyle],
) -> None:
    """Write ``nx_graph`` as a full-screen Sigma.js HTML page."""
    selected = next(
        (
            w.strip().lower()
            for w in focus_words
            if w.strip().lower() in layout
        ),
        None,
    )
    widget = Sigma(
        nx_graph,
        height=None,
        raw_height=_FULLSCREEN_HEIGHT,
        name=title,
        background_color=_BG_DARK,
        layout=_to_sigma_layout(layout),
        default_edge_type="arrow",
        default_node_label_color=_LABEL_LIGHT,
        clickable_edges=True,
        hide_info_panel=False,
        hide_search=False,
        hide_edges_on_move=False,
        label_density=0.75,
        label_rendered_size_threshold=5,
        node_size="out_deg",
        edge_color="kind",
        edge_size="width",
        selected_node=selected,
        **style,
    )
    try:
        widget.snapshot = None
        embed_minimal_html(
            out_path,
            views=[widget],
            title=title,
            state=dependency_state([widget]),
            indent=None,
        )
    finally:
        widget.close()
