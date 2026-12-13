"""Directed graphs built with rustworkx, HoloViews, and Datashader."""

import math
import time
from collections import Counter, defaultdict, deque
from dataclasses import dataclass
from typing import TYPE_CHECKING

import holoviews as hv
import pandas as pd
import rustworkx as rx
from bokeh.resources import CDN, INLINE
from datashader.layout import forceatlas2_layout
from holoviews.operation.datashader import datashade, dynspread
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

from polmorfex.stages.stage02_word_relations import (
    DEFAULT_OUTPUT_DIR as DEFAULT_STAGE02_DIR,
)

if TYPE_CHECKING:
    from pathlib import Path

DEFAULT_GRAPHS_DIR = DEFAULT_STAGE02_DIR / "graphs"
DEFAULT_TOP_DERIV_TABS = 20
DEFAULT_TOP_INFL_MULTILEVEL = 15
DEFAULT_TOP_INFL_PARADIGMS = 5
DEFAULT_SERVER_PORT = 5006

_SOURCE_SHORT: tuple[str, ...] = ("meta", "sgjp", "polimorf", "nkjp1m")
_MIN_MULTI_PARENTS = 2
_MAX_TITLE_ROOTS = 3
_MAX_EDGE_LABELS = 140
_MAX_OVERVIEW_HOVER_NODES = 1200
_TWO_NODE_COMP = 2
_GRAPH_WIDTH = 920
_GRAPH_HEIGHT = 640
_OVERVIEW_WIDTH = 1280
_OVERVIEW_HEIGHT = 760
_TABLE_WIDTH = 420
_TILE_SPACING = 3.2
_SPRING_ITERS_OVERVIEW = 25
_SPRING_ITERS_DETAIL = 60
_FA2_ITERS = 40

_POS_COLORS: dict[str, str] = {
    "N": "#2563eb",
    "V": "#059669",
    "J": "#d97706",
    "R": "#7c3aed",
    "U": "#64748b",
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
    """Parameters controlling Stage 02 directed-graph generation."""

    stage02_dir: Path = DEFAULT_STAGE02_DIR
    output_dir: Path = DEFAULT_GRAPHS_DIR
    top_deriv_components: int = DEFAULT_TOP_DERIV_TABS
    top_infl_multilevel: int = DEFAULT_TOP_INFL_MULTILEVEL
    top_infl_paradigms: int = DEFAULT_TOP_INFL_PARADIGMS
    focus_words: tuple[str, ...] = ()
    use_cdn: bool = False


@dataclass(frozen=True, slots=True)
class Stage02GraphsResult:
    """Summary of exported rustworkx + HoloViews + Datashader graphs."""

    derivations_html: Path
    inflections_html: Path
    derivations_components: int
    inflections_components: int
    derivations_total_nodes: int
    derivations_total_edges: int
    inflections_multilevel_total: int
    elapsed_seconds: float


@dataclass(frozen=True, slots=True)
class _DerivEntry:
    """Selected derivational component ready for HoloViews rendering."""

    title: str
    subtitle: str
    graph: rx.PyDiGraph[DerivNode, DerivEdge]
    has_cycle: bool


@dataclass(frozen=True, slots=True)
class _InflEntry:
    """Selected inflectional component ready for HoloViews rendering."""

    title: str
    subtitle: str
    graph: rx.PyDiGraph[str, str]
    has_cycle: bool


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


def _compute_rx_layout[N, E](
    graph: rx.PyDiGraph[N, E],
    layout_name: str,
) -> dict[int, tuple[float, float]]:
    if layout_name == "hierarchical-lr":
        return _hierarchical_layout_rx(graph)
    if layout_name == "forceatlas2":
        nodes = list(graph.node_indices())
        edges = list(graph.edge_list())
        seed_pos = rx.spring_layout(
            graph,
            seed=42,
            num_iter=_SPRING_ITERS_OVERVIEW,
        )
        nodes_df = pd.DataFrame(
            {
                "name": nodes,
                "x": [float(seed_pos[n][0]) for n in nodes],
                "y": [float(seed_pos[n][1]) for n in nodes],
            }
        )
        edges_df = pd.DataFrame(
            {
                "source": [u for u, _ in edges],
                "target": [v for _, v in edges],
            }
        )
        fa_df = forceatlas2_layout(
            nodes_df,
            edges_df,
            iterations=_FA2_ITERS,
            seed=42,
        )
        return {
            int(row_name): (float(row_x), float(row_y))
            for row_name, row_x, row_y in zip(
                fa_df["name"].tolist(),
                fa_df["x"].tolist(),
                fa_df["y"].tolist(),
                strict=True,
            )
        }
    raw = rx.spring_layout(graph, seed=42, num_iter=_SPRING_ITERS_DETAIL)
    return {n: (float(raw[n][0]), float(raw[n][1])) for n in raw}


def _tiled_overview_layout[N, E](
    graph: rx.PyDiGraph[N, E],
    comps: list[set[int]],
) -> dict[int, tuple[float, float]]:
    cols = max(1, math.ceil(math.sqrt(len(comps))))
    coords: dict[int, tuple[float, float]] = {}
    for comp_idx, comp in enumerate(comps):
        cx = (comp_idx % cols) * _TILE_SPACING
        cy = -(comp_idx // cols) * _TILE_SPACING
        ordered = sorted(comp)
        if len(ordered) == _TWO_NODE_COMP:
            coords[ordered[0]] = (cx - 0.65, cy)
            coords[ordered[1]] = (cx + 0.65, cy)
        else:
            sub = graph.subgraph(ordered)
            pos = rx.spring_layout(
                sub,
                seed=42,
                num_iter=_SPRING_ITERS_OVERVIEW,
            )
            for local_i, orig_i in enumerate(ordered):
                coords[orig_i] = (
                    cx + float(pos[local_i][0]),
                    cy + float(pos[local_i][1]),
                )
    return coords


def _deriv_frames(
    graph: rx.PyDiGraph[DerivNode, DerivEdge],
    coords: dict[int, tuple[float, float]],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    cyc_edges = _cycle_edges_rx(graph)
    cyc_nodes = {u for edge in cyc_edges for u in edge}
    node_ids = list(graph.node_indices())

    n_rows: list[dict[str, object]] = []
    for nid in node_ids:
        payload = graph[nid]
        in_d = graph.in_degree(nid)
        out_d = graph.out_degree(nid)
        role = (
            "root"
            if in_d == 0
            else ("multi-parent" if in_d >= _MIN_MULTI_PARENTS else "node")
        )
        color = (
            "#ef4444"
            if nid in cyc_nodes
            else _POS_COLORS.get(payload.pos, "#64748b")
        )
        n_rows.append(
            {
                "x": coords[nid][0],
                "y": coords[nid][1],
                "index": nid,
                "word": payload.word,
                "pos": payload.pos,
                "role": role,
                "in_deg": in_d,
                "out_deg": out_d,
                "color": color,
                "size": 16 if in_d == 0 else 11,
            }
        )

    e_rows: list[dict[str, object]] = []
    mid_rows: list[dict[str, object]] = []
    for src, tgt, edge in graph.weighted_edge_list():
        lbl = (
            f"-{edge.morpheme}"
            if edge.affix_type == "suffix"
            else f"{edge.morpheme}-"
        )
        in_cyc = (src, tgt) in cyc_edges
        color = (
            "#ef4444"
            if in_cyc
            else ("#2563eb" if edge.affix_type == "suffix" else "#d97706")
        )
        e_rows.append(
            {
                "source": src,
                "target": tgt,
                "base_lemma": graph[src].word,
                "word": graph[tgt].word,
                "morpheme": lbl,
                "pos": f"{edge.source_pos}→{edge.target_pos}",
                "color": color,
            }
        )
        mid_rows.append(
            {
                "x": (coords[src][0] + coords[tgt][0]) / 2.0,
                "y": (coords[src][1] + coords[tgt][1]) / 2.0,
                "label": lbl,
            }
        )
    return pd.DataFrame(n_rows), pd.DataFrame(e_rows), pd.DataFrame(mid_rows)


def _infl_frames(
    graph: rx.PyDiGraph[str, str],
    coords: dict[int, tuple[float, float]],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    cyc_edges = _cycle_edges_rx(graph)
    cyc_nodes = {u for edge in cyc_edges for u in edge}
    node_ids = list(graph.node_indices())

    n_rows: list[dict[str, object]] = []
    for nid in node_ids:
        in_d = graph.in_degree(nid)
        out_d = graph.out_degree(nid)
        if nid in cyc_nodes:
            role, color, size = "cycle", "#dc2626", 16
        elif in_d > 0 and out_d > 0:
            role, color, size = "bridge", "#d97706", 15
        elif out_d > 0:
            role, color, size = "base lemma", "#2563eb", 15
        else:
            role, color, size = "form", "#64748b", 9
        n_rows.append(
            {
                "x": coords[nid][0],
                "y": coords[nid][1],
                "index": nid,
                "word": graph[nid],
                "role": role,
                "in_deg": in_d,
                "out_deg": out_d,
                "color": color,
                "size": size,
            }
        )

    e_rows: list[dict[str, object]] = []
    for src, tgt, srcs in graph.weighted_edge_list():
        in_cyc = (src, tgt) in cyc_edges
        is_bridge = graph.out_degree(tgt) > 0
        color = (
            "#dc2626" if in_cyc else ("#d97706" if is_bridge else "#94a3b8")
        )
        e_rows.append(
            {
                "source": src,
                "target": tgt,
                "base_lemma": graph[src],
                "word": graph[tgt],
                "sources": srcs,
                "cycle": "yes" if in_cyc else "no",
                "color": color,
            }
        )
    return pd.DataFrame(n_rows), pd.DataFrame(e_rows)


def _render_deriv_component(
    entry: _DerivEntry,
    *,
    layout_name: str = "hierarchical-lr",
) -> Row:
    coords = _compute_rx_layout(entry.graph, layout_name)
    nodes_df, edges_df, mid_df = _deriv_frames(entry.graph, coords)
    nodes = hv.Nodes(
        nodes_df,
        kdims=["x", "y", "index"],
        vdims=["word", "pos", "role", "in_deg", "out_deg", "color", "size"],
    )
    hv_graph = hv.Graph(
        (edges_df, nodes),
        kdims=["source", "target"],
        vdims=["morpheme", "pos", "color"],
    ).opts(
        title=f"{entry.title} — {entry.subtitle}",
        directed=True,
        arrowhead_length=0.035,
        node_color="color",
        node_size="size",
        edge_color="color",
        edge_line_width=1.8,
        edge_alpha=0.8,
        inspection_policy="nodes",
        selection_policy="nodes",
        tools=["hover", "tap"],
        active_tools=["wheel_zoom"],
        xaxis=None,
        yaxis=None,
        width=_GRAPH_WIDTH,
        height=_GRAPH_HEIGHT,
    )
    node_labels = hv.Labels(
        nodes_df,
        kdims=["x", "y"],
        vdims=["word"],
    ).opts(yoffset=0.06, text_font_size="8.5pt", text_color="#0f172a")
    overlay = hv_graph * node_labels
    if len(mid_df) <= _MAX_EDGE_LABELS:
        edge_labels = hv.Labels(
            mid_df,
            kdims=["x", "y"],
            vdims=["label"],
        ).opts(text_font_size="7.5pt", text_color="#475569")
        overlay = overlay * edge_labels

    table = hv.Table(
        edges_df[["base_lemma", "word", "morpheme", "pos"]],
        kdims=["base_lemma", "word"],
        vdims=["morpheme", "pos"],
    ).opts(width=_TABLE_WIDTH, height=_GRAPH_HEIGHT)
    return Row(overlay, table)


def _render_infl_component(
    entry: _InflEntry,
    *,
    layout_name: str = "spring",
) -> Row:
    coords = _compute_rx_layout(entry.graph, layout_name)
    nodes_df, edges_df = _infl_frames(entry.graph, coords)
    nodes = hv.Nodes(
        nodes_df,
        kdims=["x", "y", "index"],
        vdims=["word", "role", "in_deg", "out_deg", "color", "size"],
    )
    hv_graph = hv.Graph(
        (edges_df, nodes),
        kdims=["source", "target"],
        vdims=["sources", "cycle", "color"],
    ).opts(
        title=f"{entry.title} — {entry.subtitle}",
        directed=True,
        arrowhead_length=0.03,
        node_color="color",
        node_size="size",
        edge_color="color",
        edge_line_width=1.5,
        edge_alpha=0.75,
        inspection_policy="nodes",
        selection_policy="nodes",
        tools=["hover", "tap"],
        active_tools=["wheel_zoom"],
        xaxis=None,
        yaxis=None,
        width=_GRAPH_WIDTH,
        height=_GRAPH_HEIGHT,
    )
    node_labels = hv.Labels(
        nodes_df,
        kdims=["x", "y"],
        vdims=["word"],
    ).opts(yoffset=0.05, text_font_size="8pt", text_color="#0f172a")
    table = hv.Table(
        edges_df[["base_lemma", "word", "sources", "cycle"]],
        kdims=["base_lemma", "word"],
        vdims=["sources", "cycle"],
    ).opts(width=_TABLE_WIDTH, height=_GRAPH_HEIGHT)
    return Row(hv_graph * node_labels, table)


def _build_datashader_overview(
    nodes_df: pd.DataFrame,
    edges_df: pd.DataFrame,
    title: str,
    *,
    dynamic: bool,
) -> hv.Overlay:
    nodes = hv.Nodes(
        nodes_df[["x", "y", "index"]],
        kdims=["x", "y", "index"],
    )
    graph = hv.Graph(
        (edges_df[["source", "target"]], nodes),
        kdims=["source", "target"],
    )
    shaded = dynspread(
        datashade(
            graph,
            cmap=["#93c5fd", "#2563eb", "#1e3a8a"],
            width=_OVERVIEW_WIDTH,
            height=_OVERVIEW_HEIGHT,
            dynamic=dynamic,
            min_alpha=90,
        ),
        threshold=0.5,
        max_px=2,
        dynamic=dynamic,
    ).opts(
        title=title,
        width=_OVERVIEW_WIDTH,
        height=_OVERVIEW_HEIGHT,
        xaxis=None,
        yaxis=None,
        active_tools=["wheel_zoom"],
    )
    hub_df = nodes_df.nlargest(_MAX_OVERVIEW_HOVER_NODES, "out_deg")
    hub_points = hv.Points(
        hub_df,
        kdims=["x", "y"],
        vdims=["word", "role", "in_deg", "out_deg", "color"],
    ).opts(
        color="color",
        size=6,
        alpha=0.85,
        tools=["hover"],
    )
    return shaded * hub_points


def _make_deriv_entry(
    graph: rx.PyDiGraph[DerivNode, DerivEdge],
    comp: set[int],
) -> _DerivEntry:
    sub = graph.subgraph(sorted(comp))
    cyc = _cycle_edges_rx(sub)
    roots = sorted(
        sub[n].word for n in sub.node_indices() if sub.in_degree(n) == 0
    )
    seeds = (
        roots[:_MAX_TITLE_ROOTS]
        or sorted(sub[n].word for n in sub.node_indices())[:2]
    )
    title = ", ".join(seeds)
    if len(roots) > _MAX_TITLE_ROOTS:
        title += f" (+{len(roots) - _MAX_TITLE_ROOTS})"
    if cyc:
        title += " [cycle]"
    subtitle = (
        f"{sub.num_nodes()} nodes, {sub.num_edges()} edges, "
        f"{len(roots)} root(s)"
    )
    return _DerivEntry(
        title=title,
        subtitle=subtitle,
        graph=sub,
        has_cycle=bool(cyc),
    )


def _select_derivation_entries(
    graph: rx.PyDiGraph[DerivNode, DerivEdge],
    comps: list[set[int]],
    top_n: int,
    focus_words: tuple[str, ...],
) -> list[_DerivEntry]:
    selected: list[int] = []
    seen: set[int] = set()
    focus_set = {w.strip().lower() for w in focus_words if w.strip()}
    if focus_set:
        word_to_idx = {graph[n].word: n for n in graph.node_indices()}
        target_ids = {word_to_idx[w] for w in focus_set if w in word_to_idx}
        for idx, comp in enumerate(comps):
            if comp & target_ids:
                selected.append(idx)
                seen.add(idx)
    for idx in range(min(top_n, len(comps))):
        if idx not in seen:
            selected.append(idx)
            seen.add(idx)
    return [_make_deriv_entry(graph, comps[idx]) for idx in selected]


def _format_source_flags(flags: tuple[str, str, str, str]) -> str:
    return ",".join(
        name
        for flag, name in zip(flags, _SOURCE_SHORT, strict=True)
        if flag == "1"
    )


def _scan_inflections_index(
    tsv_path: Path,
) -> tuple[Counter[str], list[tuple[str, str]]]:
    out_counts: Counter[str] = Counter()
    all_lemmas: set[str] = set()
    with tsv_path.open("r", encoding="utf-8") as handle:
        handle.readline()
        for line in handle:
            _, lemma, *_ = line.rstrip("\r\n").split("\t")
            out_counts[lemma] += 1
            all_lemmas.add(lemma)

    lemma_edges: list[tuple[str, str]] = []
    with tsv_path.open("r", encoding="utf-8") as handle:
        handle.readline()
        for line in handle:
            word, lemma, *_ = line.rstrip("\r\n").split("\t")
            if word in all_lemmas:
                lemma_edges.append((lemma, word))
    return out_counts, lemma_edges


def _build_lemma_skeleton(
    lemma_edges: list[tuple[str, str]],
) -> tuple[rx.PyDiGraph[str, str], list[set[int]]]:
    skel: rx.PyDiGraph[str, str] = rx.PyDiGraph()
    idx_of: dict[str, int] = {}
    for src, tgt in lemma_edges:
        s_id = idx_of.get(src)
        if s_id is None:
            s_id = skel.add_node(src)
            idx_of[src] = s_id
        t_id = idx_of.get(tgt)
        if t_id is None:
            t_id = skel.add_node(tgt)
            idx_of[tgt] = t_id
        skel.add_edge(s_id, t_id, "bridge")
    comps = [set(c) for c in rx.weakly_connected_components(skel)]
    return skel, comps


def _resolve_focus_lemmas(
    tsv_path: Path,
    focus_set: set[str],
    known_lemmas: set[str],
) -> list[str]:
    if not focus_set:
        return []
    found = set(focus_set & known_lemmas)
    with tsv_path.open("r", encoding="utf-8") as handle:
        handle.readline()
        for line in handle:
            word, lemma, *_ = line.rstrip("\r\n").split("\t")
            if word in focus_set:
                found.add(lemma)
    return sorted(found)


def _collect_edges_for_lemmas(
    tsv_path: Path,
    target_lemmas: set[str],
) -> dict[str, list[tuple[str, str]]]:
    edges_by_lemma: dict[str, list[tuple[str, str]]] = defaultdict(list)
    with tsv_path.open("r", encoding="utf-8") as handle:
        handle.readline()
        for line in handle:
            word, lemma, f0, f1, f2, f3, _ = line.rstrip("\r\n").split("\t")
            if lemma in target_lemmas:
                edges_by_lemma[lemma].append(
                    (word, _format_source_flags((f0, f1, f2, f3)))
                )
    return edges_by_lemma


def _make_infl_entry(
    edges_by_lemma: dict[str, list[tuple[str, str]]],
    group: set[str],
    category: str,
) -> _InflEntry | None:
    sub: rx.PyDiGraph[str, str] = rx.PyDiGraph()
    idx_of: dict[str, int] = {}
    for lemma in sorted(group):
        for word, srcs in edges_by_lemma.get(lemma, ()):
            s_id = idx_of.get(lemma)
            if s_id is None:
                s_id = sub.add_node(lemma)
                idx_of[lemma] = s_id
            t_id = idx_of.get(word)
            if t_id is None:
                t_id = sub.add_node(word)
                idx_of[word] = t_id
            sub.add_edge(s_id, t_id, srcs)
    if sub.num_edges() == 0:
        return None
    cyc = _cycle_edges_rx(sub)
    lemmas = sorted(
        sub[n] for n in sub.node_indices() if sub.out_degree(n) > 0
    )
    roots = sorted(
        sub[n]
        for n in sub.node_indices()
        if sub.in_degree(n) == 0 and sub.out_degree(n) > 0
    )
    seeds = roots[:_MAX_TITLE_ROOTS] or lemmas[:_MAX_TITLE_ROOTS]
    title = ", ".join(seeds)
    if len(lemmas) > len(seeds):
        title += f" (+{len(lemmas) - len(seeds)})"
    if cyc:
        title += " [cycle]"
    subtitle = (
        f"{category} | {len(lemmas)} lemma(s), "
        f"{sub.num_nodes()} nodes, {sub.num_edges()} edges"
    )
    return _InflEntry(
        title=title,
        subtitle=subtitle,
        graph=sub,
        has_cycle=bool(cyc),
    )


def _select_inflection_entries(
    tsv_path: Path,
    opts: GraphBuildOptions,
) -> tuple[
    list[_InflEntry],
    rx.PyDiGraph[str, str],
    list[set[int]],
]:
    out_counts, lemma_edges = _scan_inflections_index(tsv_path)
    skel, raw_comps = _build_lemma_skeleton(lemma_edges)
    skel_comps = sorted(
        raw_comps,
        key=lambda c: (
            -len(c),
            -sum(out_counts[skel[n]] for n in c),
            min(skel[n] for n in c),
        ),
    )
    lemma_to_comp = {
        skel[n]: idx for idx, comp in enumerate(skel_comps) for n in comp
    }

    selected_groups: list[tuple[str, set[str]]] = []
    used_lemmas: set[str] = set()

    focus_set = {w.strip().lower() for w in opts.focus_words if w.strip()}
    for lemma in _resolve_focus_lemmas(tsv_path, focus_set, set(out_counts)):
        if lemma in used_lemmas:
            continue
        if lemma in lemma_to_comp:
            group = {skel[n] for n in skel_comps[lemma_to_comp[lemma]]}
            selected_groups.append(("focus / multi-level", group))
            used_lemmas |= group
        else:
            selected_groups.append(("focus paradigm", {lemma}))
            used_lemmas.add(lemma)

    for comp in skel_comps[: opts.top_infl_multilevel]:
        group = {skel[n] for n in comp}
        if not (group & used_lemmas):
            selected_groups.append(("multi-level", group))
            used_lemmas |= group

    added = 0
    for lemma, _ in out_counts.most_common():
        if added >= opts.top_infl_paradigms:
            break
        if lemma not in used_lemmas:
            selected_groups.append(("large paradigm", {lemma}))
            used_lemmas.add(lemma)
            added += 1

    edges_by_lemma = _collect_edges_for_lemmas(tsv_path, used_lemmas)
    entries = [
        entry
        for category, group in selected_groups
        if (entry := _make_infl_entry(edges_by_lemma, group, category))
        is not None
    ]
    return entries, skel, skel_comps


def _build_deriv_overview(
    graph: rx.PyDiGraph[DerivNode, DerivEdge],
    comps: list[set[int]],
    *,
    dynamic: bool,
) -> hv.Overlay:
    coords = _tiled_overview_layout(graph, comps)
    nodes_df, edges_df, _ = _deriv_frames(graph, coords)
    return _build_datashader_overview(
        nodes_df,
        edges_df,
        title=(
            f"All Derivations ({graph.num_nodes():,} nodes, "
            f"{graph.num_edges():,} edges, {len(comps):,} families) — "
            "Datashader"
        ),
        dynamic=dynamic,
    )


def _build_infl_overview(
    skel: rx.PyDiGraph[str, str],
    comps: list[set[int]],
    *,
    dynamic: bool,
) -> hv.Overlay:
    coords = _tiled_overview_layout(skel, comps)
    nodes_df, edges_df = _infl_frames(skel, coords)
    return _build_datashader_overview(
        nodes_df,
        edges_df,
        title=(
            f"All Multi-Level Inflection Chains & Cycles "
            f"({skel.num_nodes():,} bridge lemmas, {skel.num_edges():,} "
            f"edges, {len(comps):,} components) — Datashader"
        ),
        dynamic=dynamic,
    )


def build_stage02_graphs(
    options: GraphBuildOptions | None = None,
) -> Stage02GraphsResult:
    """Export Stage 02 directed graphs (rustworkx + HoloViews)."""
    t0 = time.perf_counter()
    _init_holoviz()
    opts = options if options is not None else GraphBuildOptions()
    opts.output_dir.mkdir(parents=True, exist_ok=True)
    resources = CDN if opts.use_cdn else INLINE

    deriv_graph = build_derivations_digraph(
        opts.stage02_dir / "derivations.tsv"
    )
    deriv_comps = sorted(
        (set(c) for c in rx.weakly_connected_components(deriv_graph)),
        key=lambda c: (-len(c), min(deriv_graph[n].word for n in c)),
    )
    deriv_entries = _select_derivation_entries(
        deriv_graph,
        deriv_comps,
        opts.top_deriv_components,
        opts.focus_words,
    )
    deriv_tabs = Tabs(
        (
            "Full Graph (Datashader)",
            _build_deriv_overview(deriv_graph, deriv_comps, dynamic=False),
        ),
        *[
            (entry.title, _render_deriv_component(entry))
            for entry in deriv_entries
        ],
    )
    deriv_html = opts.output_dir / "derivations_graph.html"
    deriv_tabs.save(
        deriv_html,
        title="Stage 02 — Derivations (rustworkx + HoloViews + Datashader)",
        resources=resources,
    )

    infl_entries, skel, skel_comps = _select_inflection_entries(
        opts.stage02_dir / "inflections.tsv",
        opts,
    )
    infl_tabs = Tabs(
        (
            "All Chains & Cycles (Datashader)",
            _build_infl_overview(skel, skel_comps, dynamic=False),
        ),
        *[
            (entry.title, _render_infl_component(entry))
            for entry in infl_entries
        ],
    )
    infl_html = opts.output_dir / "inflections_graph.html"
    infl_tabs.save(
        infl_html,
        title="Stage 02 — Inflections (rustworkx + HoloViews + Datashader)",
        resources=resources,
    )

    return Stage02GraphsResult(
        derivations_html=deriv_html,
        inflections_html=infl_html,
        derivations_components=len(deriv_entries),
        inflections_components=len(infl_entries),
        derivations_total_nodes=deriv_graph.num_nodes(),
        derivations_total_edges=deriv_graph.num_edges(),
        inflections_multilevel_total=len(skel_comps),
        elapsed_seconds=round(time.perf_counter() - t0, 2),
    )


@dataclass(frozen=True, slots=True)
class _LiveGraphStore:
    """In-memory rustworkx indices for the live HoloViz Panel app."""

    deriv_graph: rx.PyDiGraph[DerivNode, DerivEdge]
    deriv_comps: list[set[int]]
    deriv_entries: list[_DerivEntry]
    deriv_word_to_comp: dict[str, set[int]]
    infl_path: Path
    infl_entries: list[_InflEntry]
    infl_skel: rx.PyDiGraph[str, str]
    infl_skel_comps: list[set[int]]
    infl_counts: Counter[str]
    infl_lemma_to_group: dict[str, set[str]]

    def render_view(
        self,
        mode: str,
        *,
        show_overview: bool,
        layout_name: str,
        comp_title: str,
        word_query: str,
    ) -> object:
        if show_overview:
            if mode == "Derivations":
                return _build_deriv_overview(
                    self.deriv_graph,
                    self.deriv_comps,
                    dynamic=True,
                )
            return _build_infl_overview(
                self.infl_skel,
                self.infl_skel_comps,
                dynamic=True,
            )
        query = word_query.strip().lower()
        if mode == "Derivations":
            if query and query in self.deriv_word_to_comp:
                entry = _make_deriv_entry(
                    self.deriv_graph,
                    self.deriv_word_to_comp[query],
                )
                return _render_deriv_component(entry, layout_name=layout_name)
            match = next(
                (e for e in self.deriv_entries if e.title == comp_title),
                self.deriv_entries[0],
            )
            return _render_deriv_component(match, layout_name=layout_name)
        if query:
            lemmas = _resolve_focus_lemmas(
                self.infl_path,
                {query},
                set(self.infl_counts),
            )
            if lemmas:
                group = self.infl_lemma_to_group.get(lemmas[0], {lemmas[0]})
                edges_by = _collect_edges_for_lemmas(self.infl_path, group)
                found = _make_infl_entry(edges_by, group, "search")
                if found is not None:
                    return _render_infl_component(
                        found,
                        layout_name=layout_name,
                    )
        match_i = next(
            (e for e in self.infl_entries if e.title == comp_title),
            self.infl_entries[0],
        )
        return _render_infl_component(match_i, layout_name=layout_name)


def _load_live_store(stage02_dir: Path) -> _LiveGraphStore:
    deriv_graph = build_derivations_digraph(stage02_dir / "derivations.tsv")
    deriv_comps = sorted(
        (set(c) for c in rx.weakly_connected_components(deriv_graph)),
        key=lambda c: (-len(c), min(deriv_graph[n].word for n in c)),
    )
    deriv_entries = _select_derivation_entries(
        deriv_graph,
        deriv_comps,
        DEFAULT_TOP_DERIV_TABS,
        (),
    )
    deriv_word_to_comp = {
        deriv_graph[n].word: comp for comp in deriv_comps for n in comp
    }
    infl_path = stage02_dir / "inflections.tsv"
    infl_counts, _ = _scan_inflections_index(infl_path)
    infl_entries, skel, skel_comps = _select_inflection_entries(
        infl_path,
        GraphBuildOptions(stage02_dir=stage02_dir),
    )
    infl_lemma_to_group = {
        skel[n]: {skel[m] for m in comp} for comp in skel_comps for n in comp
    }
    return _LiveGraphStore(
        deriv_graph=deriv_graph,
        deriv_comps=deriv_comps,
        deriv_entries=deriv_entries,
        deriv_word_to_comp=deriv_word_to_comp,
        infl_path=infl_path,
        infl_entries=infl_entries,
        infl_skel=skel,
        infl_skel_comps=skel_comps,
        infl_counts=infl_counts,
        infl_lemma_to_group=infl_lemma_to_group,
    )


def serve_stage02_graphs(
    stage02_dir: Path = DEFAULT_STAGE02_DIR,
    *,
    port: int = DEFAULT_SERVER_PORT,
) -> None:
    """Start a HoloViz Panel server with dynamic Datashader zooming."""
    _init_holoviz()
    store = _load_live_store(stage02_dir)

    mode_w = widgets.RadioButtonGroup(
        name="Dataset",
        options=["Derivations", "Inflections"],
        value="Derivations",
    )
    overview_w = widgets.Checkbox(
        name="Full Graph (Dynamic Datashader)",
        value=True,
    )
    layout_w = widgets.Select(
        name="Layout",
        options=["hierarchical-lr", "spring", "forceatlas2"],
        value="hierarchical-lr",
    )
    comp_w = widgets.Select(
        name="Top Component",
        options=[e.title for e in store.deriv_entries],
        value=store.deriv_entries[0].title,
    )
    word_w = widgets.TextInput(
        name="Jump to any word",
        placeholder="e.g. pisać, dom, być, abak...",
    )

    def _bound_view(
        mode: str,
        *,
        show_overview: bool,
        layout_name: str,
        comp_title: str,
        word_query: str,
    ) -> object:
        titles = (
            [e.title for e in store.deriv_entries]
            if mode == "Derivations"
            else [e.title for e in store.infl_entries]
        )
        if list(comp_w.options) != titles:
            comp_w.options = titles
            comp_w.value = titles[0]
        return store.render_view(
            mode,
            show_overview=show_overview,
            layout_name=layout_name,
            comp_title=comp_title,
            word_query=word_query,
        )

    view = bind(
        _bound_view,
        mode=mode_w,
        show_overview=overview_w,
        layout_name=layout_w,
        comp_title=comp_w,
        word_query=word_w,
    )
    app = Column(
        Row(mode_w, overview_w, layout_w, comp_w, word_w),
        view,
    )
    serve(
        app,
        port=port,
        show=True,
        title="polmorfex — rustworkx + HoloViews + Datashader",
    )
