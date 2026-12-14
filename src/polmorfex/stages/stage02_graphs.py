"""Full-scale directed graphs with rustworkx, HoloViews, Datashader."""

import math
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import TYPE_CHECKING

import datashader as ds
import datashader.transfer_functions as tf
import holoviews as hv
import numpy as np
import pandas as pd
import rustworkx as rx
from bokeh.resources import CDN, INLINE
from panel import (
    Column,
    Row,
    Tabs,
    bind,
    serve,
    widgets,
)
from panel import (
    extension as panel_extension,
)
from panel.pane import HoloViews

from polmorfex.stages.stage02_word_relations import (
    DEFAULT_OUTPUT_DIR as DEFAULT_STAGE02_DIR,
)

if TYPE_CHECKING:
    from pathlib import Path

DEFAULT_GRAPHS_DIR = DEFAULT_STAGE02_DIR / "graphs"
DEFAULT_SERVER_PORT = 5006

_MIN_MULTI_PARENTS = 2
_TWO_NODE_COMP = 2
_MAX_TITLE_ROOTS = 3
_MAX_ZOOM_WORD_LABELS = 180
_MAX_ZOOM_CLUSTER_LABELS = 45
_TOP_PICKER_COMPONENTS = 40
_CANVAS_WIDTH = 1360
_CANVAS_HEIGHT = 820
_DETAIL_WIDTH = 1040
_DETAIL_HEIGHT = 760
_TABLE_WIDTH = 400
_TILE_SPACING = 3.8
_DEFAULT_TILE_COLS = 4
_DEFAULT_TILE_ROWS = 3
_SPRING_ITERS_OVERVIEW = 25
_SPRING_ITERS_DETAIL = 65

_DERIV_EDGE_COLORS: dict[str, str] = {
    "suffix": "#38bdf8",
    "prefix": "#f59e0b",
    "cycle": "#ef4444",
}
_DERIV_NODE_COLORS: dict[str, str] = {
    "root": "#f8fafc",
    "multi-parent": "#facc15",
    "node": "#60a5fa",
    "cycle": "#ef4444",
}
_INFL_EDGE_COLORS: dict[str, str] = {
    "leaf": "#38bdf8",
    "bridge": "#f59e0b",
    "cycle": "#ef4444",
}
_INFL_NODE_COLORS: dict[str, str] = {
    "base lemma": "#f8fafc",
    "bridge": "#fb923c",
    "cycle": "#ef4444",
}
_POS_COLORS: dict[str, str] = {
    "N": "#3b82f6",
    "V": "#10b981",
    "J": "#f59e0b",
    "R": "#a855f7",
    "U": "#94a3b8",
}


@dataclass(frozen=True, slots=True)
class DerivNode:
    """Node payload in the derivations ``rustworkx.PyDiGraph``."""

    word: str
    pos: str


@dataclass(frozen=True, slots=True)
class DerivEdge:
    """Edge payload in the derivations ``rustworkx.PyDiGraph``."""

    morpheme: str
    affix_type: str
    source_pos: str
    target_pos: str
    sources: str


@dataclass(frozen=True, slots=True)
class GraphBuildOptions:
    """Parameters controlling Stage 02 Datashader graph export."""

    stage02_dir: Path = DEFAULT_STAGE02_DIR
    output_dir: Path = DEFAULT_GRAPHS_DIR
    focus_words: tuple[str, ...] = ()
    use_cdn: bool = False


@dataclass(frozen=True, slots=True)
class Stage02GraphsResult:
    """Summary of exported rustworkx + HoloViews + Datashader graphs."""

    derivations_html: Path
    inflections_html: Path
    derivations_nodes: int
    derivations_edges: int
    inflections_lemmas: int
    inflections_edges: int
    inflections_multilevel_total: int
    elapsed_seconds: float


@dataclass(frozen=True, slots=True)
class _RasterGraphData:
    """Y-sorted 2D coordinates for fast O(log N) Datashader slicing."""

    title: str
    nodes_df: pd.DataFrame
    edges_df: pd.DataFrame
    cluster_labels_df: pd.DataFrame
    edge_colors: dict[str, str]
    node_colors: dict[str, str]


def _make_sorted_raster(
    title: str,
    nodes_df: pd.DataFrame,
    edges_df: pd.DataFrame,
    cluster_labels_df: pd.DataFrame,
    palettes: tuple[dict[str, str], dict[str, str]],
) -> _RasterGraphData:
    edge_colors, node_colors = palettes
    return _RasterGraphData(
        title=title,
        nodes_df=nodes_df.sort_values("y", kind="mergesort").reset_index(
            drop=True
        ),
        edges_df=edges_df.sort_values("y0", kind="mergesort").reset_index(
            drop=True
        ),
        cluster_labels_df=cluster_labels_df.sort_values(
            "y",
            kind="mergesort",
        ).reset_index(drop=True),
        edge_colors=edge_colors,
        node_colors=node_colors,
    )


def _init_holoviz() -> None:
    hv.extension("bokeh")
    panel_extension()


def build_derivations_digraph(
    tsv_path: Path,
) -> rx.PyDiGraph[DerivNode, DerivEdge]:
    """Build a ``rustworkx.PyDiGraph`` (``base_lemma -> word``)."""
    graph: rx.PyDiGraph[DerivNode, DerivEdge] = rx.PyDiGraph()
    node_idx: dict[str, int] = {}
    with tsv_path.open("r", encoding="utf-8") as handle:
        handle.readline()
        for line in handle:
            word, lemma, morph, atype, src_pos, tgt_pos, sources = line.rstrip(
                "\r\n"
            ).split("\t")
            src_id = node_idx.get(lemma)
            if src_id is None:
                src_id = graph.add_node(DerivNode(word=lemma, pos=src_pos))
                node_idx[lemma] = src_id
            tgt_id = node_idx.get(word)
            if tgt_id is None:
                tgt_id = graph.add_node(DerivNode(word=word, pos=tgt_pos))
                node_idx[word] = tgt_id
            else:
                graph[tgt_id] = DerivNode(word=word, pos=tgt_pos)
            graph.add_edge(
                src_id,
                tgt_id,
                DerivEdge(
                    morpheme=morph,
                    affix_type=atype,
                    source_pos=src_pos,
                    target_pos=tgt_pos,
                    sources=sources,
                ),
            )
    return graph


def _cycle_edges_rx[N, E](
    graph: rx.PyDiGraph[N, E],
) -> set[tuple[int, int]]:
    edges: set[tuple[int, int]] = set()
    for cycle in rx.simple_cycles(graph):
        size = len(cycle)
        for idx, node in enumerate(cycle):
            edges.add((node, cycle[(idx + 1) % size]))
    return edges


def _tiled_rx_layout[N, E](
    graph: rx.PyDiGraph[N, E],
    comps: list[set[int]],
) -> tuple[dict[int, tuple[float, float]], list[tuple[float, float]]]:
    cols = max(1, math.ceil(math.sqrt(len(comps))))
    coords: dict[int, tuple[float, float]] = {}
    centers: list[tuple[float, float]] = []
    for comp_idx, comp in enumerate(comps):
        cx = (comp_idx % cols) * _TILE_SPACING
        cy = -(comp_idx // cols) * _TILE_SPACING
        centers.append((cx, cy))
        ordered = sorted(comp)
        if len(ordered) == _TWO_NODE_COMP:
            coords[ordered[0]] = (cx - 0.75, cy)
            coords[ordered[1]] = (cx + 0.75, cy)
        else:
            sub = graph.subgraph(ordered)
            pos = rx.spring_layout(
                sub,
                seed=42,
                num_iter=_SPRING_ITERS_OVERVIEW,
            )
            for local_i, orig_i in enumerate(ordered):
                coords[orig_i] = (
                    cx + float(pos[local_i][0]) * 1.15,
                    cy + float(pos[local_i][1]) * 1.15,
                )
    return coords, centers


def _hierarchical_layout_rx[N, E](
    graph: rx.PyDiGraph[N, E],
) -> dict[int, tuple[float, float]]:
    nodes = list(graph.node_indices())
    roots = [n for n in nodes if graph.in_degree(n) == 0]
    if not roots:
        roots = sorted(nodes, key=lambda n: -graph.out_degree(n))[:1]
    layers: dict[int, int] = dict.fromkeys(roots, 0)
    queue: deque[int] = deque(roots)
    while queue:
        cur = queue.popleft()
        nxt_layer = layers[cur] + 1
        for nxt in graph.successor_indices(cur):
            if nxt not in layers:
                layers[nxt] = nxt_layer
                queue.append(nxt)

    by_layer: dict[int, list[int]] = defaultdict(list)
    for node in nodes:
        by_layer[layers.get(node, 0)].append(node)
    coords: dict[int, tuple[float, float]] = {}
    max_layer = max(by_layer) if by_layer else 0
    for layer_idx, members in by_layer.items():
        x_val = (layer_idx / max(1, max_layer)) * 2.0 - 1.0
        count = len(members)
        for rank, node in enumerate(members):
            y_val = (
                0.0 if count == 1 else 1.0 - (2.0 * rank / max(1, count - 1))
            )
            coords[node] = (x_val, y_val)
    return coords


def _deriv_comp_label(
    graph: rx.PyDiGraph[DerivNode, DerivEdge],
    comp: set[int],
) -> str:
    roots = sorted(graph[n].word for n in comp if graph.in_degree(n) == 0)
    seeds = roots[:2] or sorted(graph[n].word for n in comp)[:2]
    return f"{', '.join(seeds)} ({len(comp)})"


def build_derivations_raster_data(
    tsv_path: Path,
) -> tuple[
    _RasterGraphData,
    rx.PyDiGraph[DerivNode, DerivEdge],
    list[set[int]],
]:
    """Build full-graph 2D node and edge frames for derivations."""
    graph = build_derivations_digraph(tsv_path)
    comps = sorted(
        (set(c) for c in rx.weakly_connected_components(graph)),
        key=lambda c: (-len(c), min(graph[n].word for n in c)),
    )
    coords, centers = _tiled_rx_layout(graph, comps)
    cyc_edges = _cycle_edges_rx(graph)
    cyc_nodes = {u for edge in cyc_edges for u in edge}

    n_ids = list(graph.node_indices())
    roles: list[str] = []
    for nid in n_ids:
        if nid in cyc_nodes:
            roles.append("cycle")
        elif graph.in_degree(nid) == 0:
            roles.append("root")
        elif graph.in_degree(nid) >= _MIN_MULTI_PARENTS:
            roles.append("multi-parent")
        else:
            roles.append("node")

    nodes_df = pd.DataFrame(
        {
            "x": np.array([coords[n][0] for n in n_ids], dtype=np.float32),
            "y": np.array([coords[n][1] for n in n_ids], dtype=np.float32),
            "word": [graph[n].word for n in n_ids],
            "pos": [graph[n].pos for n in n_ids],
            "role": pd.Categorical(
                roles,
                categories=list(_DERIV_NODE_COLORS),
            ),
            "in_deg": np.array(
                [graph.in_degree(n) for n in n_ids],
                dtype=np.int32,
            ),
            "out_deg": np.array(
                [graph.out_degree(n) for n in n_ids],
                dtype=np.int32,
            ),
        }
    )

    weighted = graph.weighted_edge_list()
    kinds = [
        "cycle" if (u, v) in cyc_edges else edge.affix_type
        for u, v, edge in weighted
    ]
    edges_df = pd.DataFrame(
        {
            "x0": np.array([coords[u][0] for u, _, _ in weighted], np.float32),
            "y0": np.array([coords[u][1] for u, _, _ in weighted], np.float32),
            "x1": np.array([coords[v][0] for _, v, _ in weighted], np.float32),
            "y1": np.array([coords[v][1] for _, v, _ in weighted], np.float32),
            "kind": pd.Categorical(
                kinds,
                categories=list(_DERIV_EDGE_COLORS),
            ),
        }
    )

    cluster_labels_df = pd.DataFrame(
        {
            "x": np.array([c[0] for c in centers], dtype=np.float32),
            "y": np.array([c[1] + 1.45 for c in centers], dtype=np.float32),
            "label": [_deriv_comp_label(graph, comp) for comp in comps],
        }
    )
    title = (
        f"Derivations Directed Graph ({graph.num_nodes():,} nodes, "
        f"{graph.num_edges():,} edges, {len(comps):,} families) — "
        "blue=suffix, orange=prefix, red=cycle"
    )
    return (
        _make_sorted_raster(
            title,
            nodes_df,
            edges_df,
            cluster_labels_df,
            (_DERIV_EDGE_COLORS, _DERIV_NODE_COLORS),
        ),
        graph,
        comps,
    )


def _build_inflections_skeleton(
    df: pd.DataFrame,
) -> tuple[rx.PyDiGraph[str, None], list[set[int]], set[tuple[str, str]]]:
    lemma_set = set(df["base_lemma"].unique().tolist())
    bridge_df = df[df["word"].isin(lemma_set)]
    skel: rx.PyDiGraph[str, None] = rx.PyDiGraph()
    idx_of: dict[str, int] = {}
    for base, word in zip(
        bridge_df["base_lemma"].tolist(),
        bridge_df["word"].tolist(),
        strict=True,
    ):
        u_id = idx_of.get(base)
        if u_id is None:
            u_id = skel.add_node(base)
            idx_of[base] = u_id
        v_id = idx_of.get(word)
        if v_id is None:
            v_id = skel.add_node(word)
            idx_of[word] = v_id
        skel.add_edge(u_id, v_id, None)

    comps = sorted(
        (set(c) for c in rx.weakly_connected_components(skel)),
        key=lambda c: (-len(c), min(skel[n] for n in c)),
    )
    cyc_idx = _cycle_edges_rx(skel)
    cyc_pairs = {(skel[u], skel[v]) for u, v in cyc_idx}
    return skel, comps, cyc_pairs


def _layout_inflection_lemmas(
    skel: rx.PyDiGraph[str, None],
    multi_comps: list[set[int]],
    lemma_counts: pd.Series[int],
) -> tuple[dict[str, tuple[float, float]], list[tuple[float, float, str]]]:
    multi_lemmas = {skel[n] for comp in multi_comps for n in comp}
    star_lemmas = [
        str(lemma)
        for lemma in lemma_counts.index.tolist()
        if str(lemma) not in multi_lemmas
    ]
    total_tiles = len(multi_comps) + len(star_lemmas)
    cols = max(1, math.ceil(math.sqrt(total_tiles)))

    lemma_xy: dict[str, tuple[float, float]] = {}
    cluster_rows: list[tuple[float, float, str]] = []
    tile_k = 0
    for comp in multi_comps:
        cx = (tile_k % cols) * _TILE_SPACING
        cy = -(tile_k // cols) * _TILE_SPACING
        tile_k += 1
        ordered = sorted(comp)
        sub = skel.subgraph(ordered)
        pos = rx.spring_layout(sub, seed=42, num_iter=_SPRING_ITERS_OVERVIEW)
        for local_i, orig_i in enumerate(ordered):
            lemma_xy[skel[orig_i]] = (
                cx + float(pos[local_i][0]) * 0.95,
                cy + float(pos[local_i][1]) * 0.95,
            )
        seeds = sorted(skel[n] for n in comp)[:2]
        cluster_rows.append(
            (cx, cy + 1.45, f"{', '.join(seeds)} ({len(comp)}L)")
        )

    for lemma in star_lemmas:
        cx = (tile_k % cols) * _TILE_SPACING
        cy = -(tile_k // cols) * _TILE_SPACING
        tile_k += 1
        lemma_xy[lemma] = (cx, cy)
        cluster_rows.append(
            (cx, cy + 1.35, f"{lemma} ({int(lemma_counts[lemma])})")
        )
    return lemma_xy, cluster_rows


def build_inflections_raster_data(
    tsv_path: Path,
) -> tuple[
    _RasterGraphData,
    _RasterGraphData,
    rx.PyDiGraph[str, None],
    list[set[int]],
]:
    """Build Datashader frames for all inflection edges and cycles."""
    df = pd.read_csv(
        tsv_path,
        sep="\t",
        usecols=["word", "base_lemma"],
        dtype="string",
        keep_default_na=False,
        na_filter=False,
    )
    skel, multi_comps, cyc_pairs = _build_inflections_skeleton(df)
    lemma_counts = df["base_lemma"].value_counts()
    lemma_xy, cluster_rows = _layout_inflection_lemmas(
        skel,
        multi_comps,
        lemma_counts,
    )

    ranks = df.groupby("base_lemma").cumcount().to_numpy(dtype=np.float32)
    degs = df["base_lemma"].map(lemma_counts).to_numpy(dtype=np.int32)
    angles = (2.0 * np.pi) * (ranks / np.maximum(1, degs).astype(np.float32))
    radii = np.where(degs <= 1, 0.55, 1.05).astype(np.float32)

    lx = pd.Series({k: v[0] for k, v in lemma_xy.items()}, dtype="float32")
    ly = pd.Series({k: v[1] for k, v in lemma_xy.items()}, dtype="float32")
    x0 = df["base_lemma"].map(lx).to_numpy(dtype=np.float32)
    y0 = df["base_lemma"].map(ly).to_numpy(dtype=np.float32)
    x1 = x0 + radii * np.cos(angles)
    y1 = y0 + radii * np.sin(angles)

    lemma_set = set(lemma_xy)
    bridge_mask = df["word"].isin(lemma_set).to_numpy()
    edge_kind = np.full(len(df), "leaf", dtype=object)
    if bridge_mask.any():
        bw = df.loc[bridge_mask, "word"]
        bb = df.loc[bridge_mask, "base_lemma"]
        x1[bridge_mask] = bw.map(lx).to_numpy(dtype=np.float32)
        y1[bridge_mask] = bw.map(ly).to_numpy(dtype=np.float32)
        edge_kind[bridge_mask] = [
            "cycle" if (b, w) in cyc_pairs else "bridge"
            for b, w in zip(bb.tolist(), bw.tolist(), strict=True)
        ]

    all_edges_df = pd.DataFrame(
        {
            "x0": x0,
            "y0": y0,
            "x1": x1,
            "y1": y1,
            "kind": pd.Categorical(
                edge_kind,
                categories=list(_INFL_EDGE_COLORS),
            ),
        }
    )

    cyc_lemmas = {u for pair in cyc_pairs for u in pair}
    bridge_lemmas = {skel[n] for n in skel.node_indices()}
    all_lemmas = list(lemma_xy)
    node_roles = [
        "cycle"
        if lemma in cyc_lemmas
        else ("bridge" if lemma in bridge_lemmas else "base lemma")
        for lemma in all_lemmas
    ]
    all_nodes_df = pd.DataFrame(
        {
            "x": np.array([lemma_xy[w][0] for w in all_lemmas], np.float32),
            "y": np.array([lemma_xy[w][1] for w in all_lemmas], np.float32),
            "word": all_lemmas,
            "pos": "lemma",
            "role": pd.Categorical(
                node_roles,
                categories=list(_INFL_NODE_COLORS),
            ),
            "in_deg": np.array(
                [1 if w in bridge_lemmas else 0 for w in all_lemmas],
                dtype=np.int32,
            ),
            "out_deg": np.array(
                [int(lemma_counts.get(w, 0)) for w in all_lemmas],
                dtype=np.int32,
            ),
        }
    )
    full_clusters_df = pd.DataFrame(
        {
            "x": np.array([r[0] for r in cluster_rows], dtype=np.float32),
            "y": np.array([r[1] for r in cluster_rows], dtype=np.float32),
            "label": [r[2] for r in cluster_rows],
        }
    )
    full_raster = _make_sorted_raster(
        (
            f"Inflections Full Directed Graph ({len(all_lemmas):,} lemmas, "
            f"{len(df):,} edges) — blue=leaf, orange=bridge, red=cycle"
        ),
        all_nodes_df,
        all_edges_df,
        full_clusters_df,
        (_INFL_EDGE_COLORS, _INFL_NODE_COLORS),
    )

    # Compact bridge & cycle skeleton view (10.6k components).
    skel_coords, skel_centers = _tiled_rx_layout(skel, multi_comps)
    skel_n_ids = list(skel.node_indices())
    skel_roles = [
        "cycle"
        if skel[n] in cyc_lemmas
        else ("bridge" if skel.in_degree(n) > 0 else "base lemma")
        for n in skel_n_ids
    ]
    skel_nodes_df = pd.DataFrame(
        {
            "x": np.array([skel_coords[n][0] for n in skel_n_ids], np.float32),
            "y": np.array([skel_coords[n][1] for n in skel_n_ids], np.float32),
            "word": [skel[n] for n in skel_n_ids],
            "pos": "lemma",
            "role": pd.Categorical(
                skel_roles,
                categories=list(_INFL_NODE_COLORS),
            ),
            "in_deg": np.array(
                [skel.in_degree(n) for n in skel_n_ids],
                dtype=np.int32,
            ),
            "out_deg": np.array(
                [skel.out_degree(n) for n in skel_n_ids],
                dtype=np.int32,
            ),
        }
    )
    skel_edges = list(skel.edge_list())
    skel_edges_df = pd.DataFrame(
        {
            "x0": np.array(
                [skel_coords[u][0] for u, _ in skel_edges], np.float32
            ),
            "y0": np.array(
                [skel_coords[u][1] for u, _ in skel_edges], np.float32
            ),
            "x1": np.array(
                [skel_coords[v][0] for _, v in skel_edges], np.float32
            ),
            "y1": np.array(
                [skel_coords[v][1] for _, v in skel_edges], np.float32
            ),
            "kind": pd.Categorical(
                [
                    "cycle" if (skel[u], skel[v]) in cyc_pairs else "bridge"
                    for u, v in skel_edges
                ],
                categories=list(_INFL_EDGE_COLORS),
            ),
        }
    )
    skel_clusters_df = pd.DataFrame(
        {
            "x": np.array([c[0] for c in skel_centers], dtype=np.float32),
            "y": np.array(
                [c[1] + 1.45 for c in skel_centers], dtype=np.float32
            ),
            "label": [
                f"{', '.join(sorted(skel[n] for n in comp)[:2])} ({len(comp)})"
                for comp in multi_comps
            ],
        }
    )
    skel_raster = _make_sorted_raster(
        (
            f"Inflections Chains & Cycles ({skel.num_nodes():,} lemmas, "
            f"{skel.num_edges():,} edges, {len(multi_comps):,} components) — "
            "orange=bridge, red=cycle"
        ),
        skel_nodes_df,
        skel_edges_df,
        skel_clusters_df,
        (_INFL_EDGE_COLORS, _INFL_NODE_COLORS),
    )
    return full_raster, skel_raster, skel, multi_comps


def _padded_bounds(low: float, high: float) -> tuple[float, float]:
    span = high - low
    pad = max(1.0, span * 0.03)
    return (low - pad, high + pad)


def _initial_viewport(
    data: _RasterGraphData,
    *,
    zoom_top_families: bool,
) -> tuple[tuple[float, float], tuple[float, float]]:
    x_min = float(min(data.edges_df["x0"].min(), data.edges_df["x1"].min()))
    x_max = float(max(data.edges_df["x0"].max(), data.edges_df["x1"].max()))
    y_min = float(min(data.edges_df["y0"].min(), data.edges_df["y1"].min()))
    y_max = float(max(data.edges_df["y0"].max(), data.edges_df["y1"].max()))
    full_x = _padded_bounds(x_min, x_max)
    full_y = _padded_bounds(y_min, y_max)
    if not zoom_top_families:
        return full_x, full_y
    top_x_end = min(full_x[1], _DEFAULT_TILE_COLS * _TILE_SPACING - 1.5)
    top_y_start = max(full_y[0], -(_DEFAULT_TILE_ROWS * _TILE_SPACING) + 1.5)
    if top_x_end <= full_x[0] + 1.0 or full_y[1] <= top_y_start + 1.0:
        return full_x, full_y
    return (max(full_x[0], -2.0), top_x_end), (
        top_y_start,
        min(full_y[1], 2.2),
    )


def _slice_xy(
    frame: pd.DataFrame,
    y_col: str,
    x_col: str,
    bounds: tuple[tuple[float, float], tuple[float, float]],
    pad: float,
) -> pd.DataFrame:
    xr, yr = bounds
    y_arr = frame[y_col].to_numpy()
    i0 = int(np.searchsorted(y_arr, yr[0] - pad, side="left"))
    i1 = int(np.searchsorted(y_arr, yr[1] + pad, side="right"))
    if i0 >= i1:
        return frame.iloc[0:0]
    x_arr = frame[x_col].to_numpy()[i0:i1]
    mask = (x_arr >= xr[0] - pad) & (x_arr <= xr[1] + pad)
    return frame.iloc[i0:i1][mask]


def _render_single_pass_rgb(
    data: _RasterGraphData,
    xr: tuple[float, float],
    yr: tuple[float, float],
) -> tuple[hv.RGB, pd.DataFrame, pd.DataFrame]:
    sub_e = _slice_xy(data.edges_df, "y0", "x0", (xr, yr), pad=2.5)
    sub_n = _slice_xy(data.nodes_df, "y", "x", (xr, yr), pad=1.2)
    sub_c = _slice_xy(data.cluster_labels_df, "y", "x", (xr, yr), pad=1.5)

    cvs = ds.Canvas(
        plot_width=_CANVAS_WIDTH,
        plot_height=_CANVAS_HEIGHT,
        x_range=xr,
        y_range=yr,
    )
    e_agg = cvs.line(
        sub_e,
        x=["x0", "x1"],
        y=["y0", "y1"],
        axis=1,
        agg=ds.count_cat("kind"),
    )
    e_img = tf.shade(e_agg, color_key=data.edge_colors, min_alpha=150)
    p_agg = cvs.points(sub_n, "x", "y", agg=ds.count_cat("role"))
    p_img = tf.spread(
        tf.shade(p_agg, color_key=data.node_colors, min_alpha=200),
        px=2,
    )
    stacked = tf.set_background(tf.stack(e_img, p_img), "#0f172a")
    rgba = np.flipud(
        stacked.data.view(np.uint8).reshape(
            stacked.shape[0],
            stacked.shape[1],
            4,
        )
    )
    rgb = hv.RGB(rgba, bounds=(xr[0], yr[0], xr[1], yr[1]))
    return rgb, sub_n, sub_c


def build_datashader_view(
    data: _RasterGraphData,
    *,
    dynamic: bool,
    zoom_top_families: bool = True,
) -> hv.Element:
    """Render single-pass spatially-indexed Datashader + WebGL graph."""
    x_bounds, y_bounds = _initial_viewport(
        data,
        zoom_top_families=zoom_top_families,
    )
    overlay_opts: dict[str, object] = {
        "title": data.title,
        "width": _CANVAS_WIDTH,
        "height": _CANVAS_HEIGHT,
        "xlim": x_bounds,
        "ylim": y_bounds,
        "bgcolor": "#0f172a",
        "xaxis": None,
        "yaxis": None,
        "active_tools": ["wheel_zoom"],
        "backend_opts": {"plot.output_backend": "webgl"},
    }

    if not dynamic:
        rgb, _, sub_c = _render_single_pass_rgb(data, x_bounds, y_bounds)
        cl_labels = hv.Labels(
            sub_c.head(_MAX_ZOOM_CLUSTER_LABELS),
            kdims=["x", "y"],
            vdims=["label"],
        ).opts(
            text_color="#e2e8f0",
            text_font_size="10pt",
            text_font_style="bold",
        )
        return (rgb * cl_labels).opts(**overlay_opts)

    empty_nodes = data.nodes_df.iloc[0:0]
    empty_clusters = data.cluster_labels_df.iloc[0:0]

    def _dynamic_frame(
        x_range: tuple[float, float] | None,
        y_range: tuple[float, float] | None,
    ) -> hv.Overlay:
        xr = x_range if x_range is not None else x_bounds
        yr = y_range if y_range is not None else y_bounds
        rgb, sub_n, sub_c = _render_single_pass_rgb(data, xr, yr)
        if 0 < len(sub_n) <= _MAX_ZOOM_WORD_LABELS:
            v_pts = hv.Points(
                sub_n,
                kdims=["x", "y"],
                vdims=["word", "pos", "role", "in_deg", "out_deg"],
            ).opts(size=7, color="#f8fafc", alpha=0.85, tools=["hover"])
            v_lbl = hv.Labels(
                sub_n,
                kdims=["x", "y"],
                vdims=["word"],
            ).opts(text_color="#f8fafc", text_font_size="9pt", yoffset=0.07)
            return rgb * v_pts * v_lbl
        empty_pts = hv.Points(
            empty_nodes,
            kdims=["x", "y"],
            vdims=["word", "pos", "role", "in_deg", "out_deg"],
        ).opts(size=6, color="#f8fafc", tools=["hover"])
        lbl_df = (
            sub_c
            if 0 < len(sub_c) <= _MAX_ZOOM_CLUSTER_LABELS
            else empty_clusters
        )
        c_lbl = hv.Labels(
            lbl_df,
            kdims=["x", "y"],
            vdims=["label"],
        ).opts(
            text_color="#e2e8f0",
            text_font_size="10pt",
            text_font_style="bold",
        )
        return rgb * empty_pts * c_lbl

    return hv.DynamicMap(
        _dynamic_frame,
        streams=[hv.streams.RangeXY()],
    ).opts(**overlay_opts)


def _render_focus_deriv_component(
    graph: rx.PyDiGraph[DerivNode, DerivEdge],
    comp: set[int],
) -> tuple[str, Row]:
    sub = graph.subgraph(sorted(comp))
    coords = _hierarchical_layout_rx(sub)
    cyc = _cycle_edges_rx(sub)
    n_ids = list(sub.node_indices())
    roots = sorted(sub[n].word for n in n_ids if sub.in_degree(n) == 0)
    title = ", ".join(roots[:_MAX_TITLE_ROOTS]) or sub[n_ids[0]].word
    nodes_df = pd.DataFrame(
        {
            "x": [coords[n][0] for n in n_ids],
            "y": [coords[n][1] for n in n_ids],
            "index": n_ids,
            "word": [sub[n].word for n in n_ids],
            "pos": [sub[n].pos for n in n_ids],
            "color": [_POS_COLORS.get(sub[n].pos, "#94a3b8") for n in n_ids],
        }
    )
    weighted = sub.weighted_edge_list()
    edges_df = pd.DataFrame(
        {
            "source": [u for u, _, _ in weighted],
            "target": [v for _, v, _ in weighted],
            "base_lemma": [sub[u].word for u, _, _ in weighted],
            "word": [sub[v].word for _, v, _ in weighted],
            "morpheme": [
                f"-{e.morpheme}"
                if e.affix_type == "suffix"
                else f"{e.morpheme}-"
                for _, _, e in weighted
            ],
            "color": [
                "#ef4444"
                if (u, v) in cyc
                else ("#38bdf8" if e.affix_type == "suffix" else "#f59e0b")
                for u, v, e in weighted
            ],
        }
    )
    nodes = hv.Nodes(
        nodes_df,
        kdims=["x", "y", "index"],
        vdims=["word", "pos", "color"],
    )
    hv_graph = hv.Graph(
        (edges_df, nodes),
        kdims=["source", "target"],
        vdims=["morpheme", "color"],
    ).opts(
        directed=True,
        arrowhead_length=0.035,
        node_color="color",
        node_size=14,
        edge_color="color",
        edge_line_width=1.8,
        tools=["hover", "tap"],
        active_tools=["wheel_zoom"],
    )
    labels = hv.Labels(nodes_df, kdims=["x", "y"], vdims=["word"]).opts(
        yoffset=0.06,
        text_font_size="9pt",
        text_color="#f8fafc",
    )
    composed = (hv_graph * labels).opts(
        title=(
            f"Directed family: {title} ({sub.num_nodes()} nodes, "
            f"{sub.num_edges()} edges)"
        ),
        width=_DETAIL_WIDTH,
        height=_DETAIL_HEIGHT,
        bgcolor="#0f172a",
        xaxis=None,
        yaxis=None,
        active_tools=["wheel_zoom"],
    )
    table = hv.Table(
        edges_df[["base_lemma", "word", "morpheme"]],
        kdims=["base_lemma", "word"],
        vdims=["morpheme"],
    ).opts(width=_TABLE_WIDTH, height=_DETAIL_HEIGHT)
    return f"Focus: {title}", Row(
        HoloViews(composed),
        HoloViews(table),
    )


def _render_focus_infl_component(
    tsv_path: Path,
    target_lemmas: set[str],
    label: str,
) -> tuple[str, Row] | None:
    sub: rx.PyDiGraph[str, None] = rx.PyDiGraph()
    idx_of: dict[str, int] = {}
    with tsv_path.open("r", encoding="utf-8") as handle:
        handle.readline()
        for line in handle:
            word, lemma, *_ = line.rstrip("\r\n").split("\t")
            if lemma not in target_lemmas:
                continue
            u_id = idx_of.get(lemma)
            if u_id is None:
                u_id = sub.add_node(lemma)
                idx_of[lemma] = u_id
            v_id = idx_of.get(word)
            if v_id is None:
                v_id = sub.add_node(word)
                idx_of[word] = v_id
            sub.add_edge(u_id, v_id, None)
    if sub.num_edges() == 0:
        return None
    pos = rx.spring_layout(sub, seed=42, num_iter=_SPRING_ITERS_DETAIL)
    cyc = _cycle_edges_rx(sub)
    cyc_nodes = {u for e in cyc for u in e}
    n_ids = list(sub.node_indices())
    nodes_df = pd.DataFrame(
        {
            "x": [float(pos[n][0]) for n in n_ids],
            "y": [float(pos[n][1]) for n in n_ids],
            "index": n_ids,
            "word": [sub[n] for n in n_ids],
            "color": [
                "#ef4444"
                if n in cyc_nodes
                else ("#3b82f6" if sub.out_degree(n) > 0 else "#94a3b8")
                for n in n_ids
            ],
        }
    )
    e_list = list(sub.edge_list())
    edges_df = pd.DataFrame(
        {
            "source": [u for u, _ in e_list],
            "target": [v for _, v in e_list],
            "base_lemma": [sub[u] for u, _ in e_list],
            "word": [sub[v] for _, v in e_list],
            "color": [
                "#ef4444" if (u, v) in cyc else "#64748b" for u, v in e_list
            ],
        }
    )
    nodes = hv.Nodes(
        nodes_df,
        kdims=["x", "y", "index"],
        vdims=["word", "color"],
    )
    hv_graph = hv.Graph(
        (edges_df, nodes),
        kdims=["source", "target"],
        vdims=["color"],
    ).opts(
        directed=True,
        arrowhead_length=0.03,
        node_color="color",
        node_size=12,
        edge_color="color",
        tools=["hover", "tap"],
        active_tools=["wheel_zoom"],
    )
    labels = hv.Labels(nodes_df, kdims=["x", "y"], vdims=["word"]).opts(
        yoffset=0.05,
        text_font_size="8.5pt",
        text_color="#f8fafc",
    )
    composed = (hv_graph * labels).opts(
        title=(
            f"Directed inflection: {label} ({sub.num_nodes()} nodes, "
            f"{sub.num_edges()} edges)"
        ),
        width=_DETAIL_WIDTH,
        height=_DETAIL_HEIGHT,
        bgcolor="#0f172a",
        xaxis=None,
        yaxis=None,
        active_tools=["wheel_zoom"],
    )
    table = hv.Table(
        edges_df[["base_lemma", "word"]],
        kdims=["base_lemma", "word"],
    ).opts(width=_TABLE_WIDTH, height=_DETAIL_HEIGHT)
    return f"Focus: {label}", Row(
        HoloViews(composed),
        HoloViews(table),
    )


def _find_focus_infl_tabs(
    tsv_path: Path,
    focus_words: tuple[str, ...],
    skel: rx.PyDiGraph[str, None],
    skel_comps: list[set[int]],
) -> list[tuple[str, object]]:
    focus_set = {w.strip().lower() for w in focus_words if w.strip()}
    if not focus_set:
        return []
    found_lemmas: set[str] = set()
    with tsv_path.open("r", encoding="utf-8") as handle:
        handle.readline()
        for line in handle:
            word, lemma, *_ = line.rstrip("\r\n").split("\t")
            if word in focus_set or lemma in focus_set:
                found_lemmas.add(lemma)
    lemma_to_comp = {
        skel[n]: {skel[m] for m in comp} for comp in skel_comps for n in comp
    }
    tabs: list[tuple[str, object]] = []
    seen: set[str] = set()
    for lemma in sorted(found_lemmas):
        if lemma in seen:
            continue
        group = lemma_to_comp.get(lemma, {lemma})
        seen |= group
        rendered = _render_focus_infl_component(tsv_path, group, lemma)
        if rendered is not None:
            tabs.append(rendered)
    return tabs


def build_stage02_graphs(
    options: GraphBuildOptions | None = None,
) -> Stage02GraphsResult:
    """Export pure Datashader HTML views for full Stage 02 graphs."""
    t0 = time.perf_counter()
    _init_holoviz()
    opts = options if options is not None else GraphBuildOptions()
    opts.output_dir.mkdir(parents=True, exist_ok=True)
    resources = CDN if opts.use_cdn else INLINE

    deriv_raster, deriv_graph, deriv_comps = build_derivations_raster_data(
        opts.stage02_dir / "derivations.tsv"
    )
    deriv_tabs_list: list[tuple[str, object]] = [
        (
            "Top Families (Datashader)",
            HoloViews(
                build_datashader_view(
                    deriv_raster,
                    dynamic=False,
                    zoom_top_families=True,
                )
            ),
        ),
        (
            "Full Map (Datashader)",
            HoloViews(
                build_datashader_view(
                    deriv_raster,
                    dynamic=False,
                    zoom_top_families=False,
                )
            ),
        ),
    ]
    focus_set = {w.strip().lower() for w in opts.focus_words if w.strip()}
    if focus_set:
        word_to_id = {
            deriv_graph[n].word: n for n in deriv_graph.node_indices()
        }
        target_ids = {word_to_id[w] for w in focus_set if w in word_to_id}
        deriv_tabs_list.extend(
            _render_focus_deriv_component(deriv_graph, comp)
            for comp in deriv_comps
            if comp & target_ids
        )
    deriv_html = opts.output_dir / "derivations_graph.html"
    Tabs(*deriv_tabs_list).save(
        deriv_html,
        title="Stage 02 — Derivations Full Graph (Datashader + rustworkx)",
        resources=resources,
    )

    infl_path = opts.stage02_dir / "inflections.tsv"
    full_infl, skel_infl, skel, skel_comps = build_inflections_raster_data(
        infl_path
    )
    infl_tabs_list: list[tuple[str, object]] = [
        (
            "Top Bridges & Cycles (Datashader)",
            HoloViews(
                build_datashader_view(
                    skel_infl,
                    dynamic=False,
                    zoom_top_families=True,
                )
            ),
        ),
        (
            "Full 4.81M Graph (Datashader)",
            HoloViews(
                build_datashader_view(
                    full_infl,
                    dynamic=False,
                    zoom_top_families=True,
                )
            ),
        ),
        *_find_focus_infl_tabs(infl_path, opts.focus_words, skel, skel_comps),
    ]
    infl_html = opts.output_dir / "inflections_graph.html"
    Tabs(*infl_tabs_list).save(
        infl_html,
        title="Stage 02 — Inflections Full Graph (Datashader + rustworkx)",
        resources=resources,
    )

    return Stage02GraphsResult(
        derivations_html=deriv_html,
        inflections_html=infl_html,
        derivations_nodes=deriv_graph.num_nodes(),
        derivations_edges=deriv_graph.num_edges(),
        inflections_lemmas=len(full_infl.nodes_df),
        inflections_edges=len(full_infl.edges_df),
        inflections_multilevel_total=len(skel_comps),
        elapsed_seconds=round(time.perf_counter() - t0, 2),
    )


@dataclass(frozen=True, slots=True)
class _LiveIndex:
    """Preloaded graphs and Datashader views for ``--serve``."""

    deriv_graph: rx.PyDiGraph[DerivNode, DerivEdge]
    deriv_word_to_comp: dict[str, set[int]]
    top_deriv_labels: dict[str, set[int]]
    infl_path: Path
    skel: rx.PyDiGraph[str, None]
    skel_comps: list[set[int]]
    top_infl_labels: dict[str, set[str]]
    views: dict[str, hv.Element]

    def resolve_subgraph(
        self,
        *,
        is_deriv: bool,
        picked: str,
        word_query: str,
    ) -> object | None:
        query = word_query.strip().lower()
        if query:
            if is_deriv:
                comp = self.deriv_word_to_comp.get(query)
                if comp is not None:
                    return _render_focus_deriv_component(
                        self.deriv_graph,
                        comp,
                    )[1]
            else:
                tabs = _find_focus_infl_tabs(
                    self.infl_path,
                    (query,),
                    self.skel,
                    self.skel_comps,
                )
                if tabs:
                    return tabs[0][1]
        if picked == "(Datashader map)":
            return None
        if is_deriv and picked in self.top_deriv_labels:
            return _render_focus_deriv_component(
                self.deriv_graph,
                self.top_deriv_labels[picked],
            )[1]
        if not is_deriv and picked in self.top_infl_labels:
            rendered = _render_focus_infl_component(
                self.infl_path,
                self.top_infl_labels[picked],
                picked,
            )
            if rendered is not None:
                return rendered[1]
        return None


def _load_live_index(stage02_dir: Path) -> _LiveIndex:
    deriv_raster, deriv_graph, deriv_comps = build_derivations_raster_data(
        stage02_dir / "derivations.tsv"
    )
    infl_path = stage02_dir / "inflections.tsv"
    full_infl, skel_infl, skel, skel_comps = build_inflections_raster_data(
        infl_path
    )
    return _LiveIndex(
        deriv_graph=deriv_graph,
        deriv_word_to_comp={
            deriv_graph[n].word: comp for comp in deriv_comps for n in comp
        },
        top_deriv_labels={
            _deriv_comp_label(deriv_graph, comp): comp
            for comp in deriv_comps[:_TOP_PICKER_COMPONENTS]
        },
        infl_path=infl_path,
        skel=skel,
        skel_comps=skel_comps,
        top_infl_labels={
            f"{', '.join(sorted(skel[n] for n in comp)[:2])} ({len(comp)}L)": {
                skel[n] for n in comp
            }
            for comp in skel_comps[:_TOP_PICKER_COMPONENTS]
        },
        views={
            "Derivations — Top Families (50k dynamic)": build_datashader_view(
                deriv_raster,
                dynamic=True,
                zoom_top_families=True,
            ),
            "Inflections — Bridges & Cycles (dynamic)": build_datashader_view(
                skel_infl,
                dynamic=True,
                zoom_top_families=True,
            ),
            "Inflections — Full 4.81M Graph (dynamic)": build_datashader_view(
                full_infl,
                dynamic=True,
                zoom_top_families=True,
            ),
        },
    )


def serve_stage02_graphs(
    stage02_dir: Path = DEFAULT_STAGE02_DIR,
    *,
    port: int = DEFAULT_SERVER_PORT,
) -> None:
    """Serve live dynamic Datashader zooming over Stage 02 graphs."""
    _init_holoviz()
    idx = _load_live_index(stage02_dir)

    dataset_w = widgets.RadioButtonGroup(
        name="Graph",
        options=list(idx.views),
        value="Derivations — Top Families (50k dynamic)",
    )
    picker_w = widgets.Select(
        name="Directed subgraph (optional)",
        options=["(Datashader map)", *idx.top_deriv_labels],
        value="(Datashader map)",
    )
    word_w = widgets.TextInput(
        name="Inspect any word (clear for map)",
        placeholder="e.g. pisać, dom, być, abak...",
    )

    def _active_view(
        dataset: str,
        picked: str,
        word_query: str,
    ) -> object:
        is_deriv = dataset.startswith("Derivations")
        expected_opts = [
            "(Datashader map)",
            *(idx.top_deriv_labels if is_deriv else idx.top_infl_labels),
        ]
        if list(picker_w.options) != expected_opts:
            picker_w.options = expected_opts
            picker_w.value = "(Datashader map)"
            picked = "(Datashader map)"
        sub = idx.resolve_subgraph(
            is_deriv=is_deriv,
            picked=picked,
            word_query=word_query,
        )
        return sub if sub is not None else HoloViews(idx.views[dataset])

    app = Column(
        Row(dataset_w, picker_w, word_w),
        bind(
            _active_view,
            dataset=dataset_w,
            picked=picker_w,
            word_query=word_w,
        ),
    )
    serve(
        app,
        port=port,
        show=True,
        title="polmorfex — Full-Scale Datashader Directed Graphs",
    )
