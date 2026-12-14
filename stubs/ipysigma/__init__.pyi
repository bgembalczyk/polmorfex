from collections.abc import Mapping
from pathlib import Path

class Sigma:
    @classmethod
    def write_html(
        cls,
        graph: object,
        path: str | Path,
        *,
        fullscreen: bool = False,
        name: str | None = None,
        background_color: str = ...,
        layout: Mapping[str, tuple[float, float]] | None = None,
        default_edge_type: str = ...,
        default_node_label_color: str = ...,
        clickable_edges: bool = ...,
        hide_info_panel: bool = ...,
        hide_search: bool = ...,
        hide_edges_on_move: bool = ...,
        label_density: float = ...,
        label_rendered_size_threshold: float = ...,
        node_color: str | None = None,
        node_color_palette: Mapping[str, str] | None = None,
        node_size: str | None = None,
        node_size_range: tuple[float, float] = ...,
        edge_color: str | None = None,
        edge_color_palette: Mapping[str, str] | None = None,
        edge_size: str | None = None,
        edge_size_range: tuple[float, float] = ...,
        edge_label: str | None = None,
        selected_node: str | None = None,
        camera_state: Mapping[str, float] | None = None,
    ) -> None: ...
