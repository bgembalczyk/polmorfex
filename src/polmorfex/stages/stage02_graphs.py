"""GPU-rendered WebGL directed graphs (rustworkx + ipysigma).

The graphs show ``derivations.tsv`` and ``inflections.tsv`` only:
ambiguous and deferred pairs of Stage 02 are not drawn.
"""

import math
import time
import warnings
from collections import Counter, defaultdict
from dataclasses import dataclass
from operator import itemgetter
from typing import TYPE_CHECKING, TypedDict, Unpack

import networkx as nx
import rustworkx as rx
from ipysigma import Sigma
from ipywidgets.embed import dependency_state, embed_minimal_html

from polmorfex.stages.stage02_word_relations import (
    DEFAULT_OUTPUT_DIR as DEFAULT_STAGE02_DIR,
)

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence
    from pathlib import Path

DEFAULT_GRAPHS_DIR = DEFAULT_STAGE02_DIR / "graphs"
DEFAULT_EXPAND_MULTILEVEL = 120
DEFAULT_TOP_PARADIGMS = 120

_MIN_MULTI_PARENTS = 2
_TWO_NODE_COMP = 2
_SMALL_COMP_LIMIT = 25
_SPRING_ITERS_SMALL = 40
_SPRING_ITERS_LARGE = 80
_GOLDEN_ANGLE = math.pi * (3.0 - math.sqrt(5.0))
_BG_DARK = "#0f172a"
_LABEL_LIGHT = "#f8fafc"
_FULLSCREEN_HEIGHT = "calc(100vh - 16px)"
_COORD_DECIMALS = 3

_POS_PALETTE: dict[str, str] = {
    "N": "#38bdf8",
    "V": "#34d399",
    "J": "#fbbf24",
    "R": "#c084fc",
    "U": "#94a3b8",
}
_DERIV_EDGE_PALETTE: dict[str, str] = {
    "suffix": "#3b82f6",
    "prefix": "#f59e0b",
    "cycle": "#ef4444",
}
_INFL_NODE_PALETTE: dict[str, str] = {
    "cycle": "#ef4444",
    "bridge": "#f59e0b",
    "base lemma": "#38bdf8",
    "form": "#64748b",
}
_INFL_EDGE_PALETTE: dict[str, str] = {
    "cycle": "#ef4444",
    "bridge": "#fb923c",
    "leaf": "#475569",
}


class _SigmaStyle(TypedDict, total=False):
    node_color: str
    node_color_palette: dict[str, str]
    node_size_range: tuple[float, float]
    edge_color_palette: dict[str, str]
    edge_size_range: tuple[float, float]
    edge_label: str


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
    """Parameters controlling WebGL directed-graph HTML export."""

    stage02_dir: Path = DEFAULT_STAGE02_DIR
    output_dir: Path = DEFAULT_GRAPHS_DIR
    expand_multilevel: int = DEFAULT_EXPAND_MULTILEVEL
    top_paradigms: int = DEFAULT_TOP_PARADIGMS
    focus_words: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Stage02GraphsResult:
    """Summary of exported WebGL directed-graph HTML files."""

    derivations_html: Path
    inflections_html: Path
    derivations_nodes: int
    derivations_edges: int
    derivations_families: int
    inflections_nodes: int
    inflections_edges: int
    inflections_multilevel_total: int
    elapsed_seconds: float


def _read_columns(
    tsv_path: Path,
    names: Sequence[str],
) -> Iterator[tuple[str, ...]]:
    """Yield the requested columns of each row, found by header name."""
    with tsv_path.open("r", encoding="utf-8") as handle:
        header = handle.readline().rstrip("\r\n").split("\t")
        missing = [name for name in names if name not in header]
        if missing:
            msg = f"{tsv_path} lacks columns: {', '.join(missing)}"
            raise ValueError(msg)
        pick = itemgetter(*[header.index(name) for name in names])
        for number, line in enumerate(handle, start=2):
            parts = line.rstrip("\r\n").split("\t")
            if len(parts) != len(header):
                msg = f"Malformed row at {tsv_path}:{number}"
                raise ValueError(msg)
            yield pick(parts)


def build_derivations_digraph(
    tsv_path: Path,
) -> rx.PyDiGraph[DerivNode, DerivEdge]:
    """Build a ``rustworkx.PyDiGraph`` (``base_lemma -> word``)."""
    columns = (
        "word",
        "base_lemma",
        "morpheme",
        "affix_type",
        "source_pos",
        "target_pos",
        "sources",
    )
    rows = list(_read_columns(tsv_path, columns))
    # A word's own POS wins over the POS it has as a base; ties are
    # broken alphabetically so row order never matters.
    pos_of: dict[str, str] = {}
    for _, lemma, _, _, src_pos, _, _ in rows:
        pos_of[lemma] = min(src_pos, pos_of.get(lemma, src_pos))
    target_pos: dict[str, str] = {}
    for word, _, _, _, _, tgt_pos, _ in rows:
        target_pos[word] = min(tgt_pos, target_pos.get(word, tgt_pos))
    pos_of.update(target_pos)

    graph: rx.PyDiGraph[DerivNode, DerivEdge] = rx.PyDiGraph()
    node_idx: dict[str, int] = {}

    def node_id(word: str) -> int:
        if word not in node_idx:
            node = DerivNode(word=word, pos=pos_of[word])
            node_idx[word] = graph.add_node(node)
        return node_idx[word]

    for word, lemma, morph, atype, src_pos, tgt_pos, sources in rows:
        graph.add_edge(
            node_id(lemma),
            node_id(word),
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
    """Return cycle edges: both ends in one strongly connected part."""
    component = {
        node: index
        for index, nodes in enumerate(rx.strongly_connected_components(graph))
        for node in nodes
    }
    return {
        (src, tgt)
        for src, tgt in graph.edge_list()
        if component[src] == component[tgt]
    }


def _pack_rows_by_radius(
    radii: list[float],
) -> list[tuple[float, float]]:
    """Pack variable-sized component circles in non-overlapping rows."""
    if not radii:
        return []
    total_area = sum((2.0 * r) ** 2 for r in radii)
    target_width = max(max(radii) * 4.0, math.sqrt(total_area) * 1.15)
    centers: list[tuple[float, float]] = []
    cur_x = 0.0
    cur_y = 0.0
    row_height = 0.0

    for rad in radii:
        box = rad * 2.4
        if cur_x > 0.0 and cur_x + box > target_width:
            cur_x = 0.0
            cur_y -= row_height
            row_height = 0.0
        centers.append((cur_x + box / 2.0, cur_y - box / 2.0))
        cur_x += box
        row_height = max(row_height, box)
    return centers


def _layout_rx_components[N, E](
    graph: rx.PyDiGraph[N, E],
    comps: list[set[int]],
) -> dict[int, tuple[float, float]]:
    radii = [max(1.0, 0.75 * math.sqrt(len(comp))) for comp in comps]
    centers = _pack_rows_by_radius(radii)
    coords: dict[int, tuple[float, float]] = {}

    for comp, rad, (cx, cy) in zip(comps, radii, centers, strict=True):
        ordered = sorted(comp)
        if len(ordered) == _TWO_NODE_COMP:
            coords[ordered[0]] = (cx - 0.55, cy)
            coords[ordered[1]] = (cx + 0.55, cy)
            continue
        sub = graph.subgraph(ordered)
        iters = (
            _SPRING_ITERS_SMALL
            if len(ordered) <= _SMALL_COMP_LIMIT
            else _SPRING_ITERS_LARGE
        )
        pos = rx.spring_layout(sub, seed=42, num_iter=iters)
        for local_i, orig_i in enumerate(ordered):
            coords[orig_i] = (
                cx + float(pos[local_i][0]) * rad,
                cy + float(pos[local_i][1]) * rad,
            )
    return coords


def _to_sigma_layout(
    layout: dict[str, tuple[float, float]],
) -> dict[str, dict[str, float]]:
    return {
        node: {"x": round(x, _COORD_DECIMALS), "y": round(y, _COORD_DECIMALS)}
        for node, (x, y) in layout.items()
    }


def _render_sigma(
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


def _export_derivations_webgl(
    tsv_path: Path,
    out_path: Path,
    focus_words: tuple[str, ...],
) -> tuple[int, int, int]:
    rx_graph = build_derivations_digraph(tsv_path)
    comps = sorted(
        (set(c) for c in rx.weakly_connected_components(rx_graph)),
        key=lambda c: (-len(c), min(rx_graph[n].word for n in c)),
    )
    coords = _layout_rx_components(rx_graph, comps)
    cyc_edges = _cycle_edges_rx(rx_graph)
    comp_size_of = {nid: len(comp) for comp in comps for nid in comp}

    nx_graph: nx.DiGraph[str] = nx.DiGraph()
    layout: dict[str, tuple[float, float]] = {}

    for nid in rx_graph.node_indices():
        node = rx_graph[nid]
        in_d = rx_graph.in_degree(nid)
        out_d = rx_graph.out_degree(nid)
        role = (
            "root"
            if in_d == 0
            else ("multi-parent" if in_d >= _MIN_MULTI_PARENTS else "node")
        )
        nx_graph.add_node(
            node.word,
            pos=node.pos,
            role=role,
            in_deg=in_d,
            out_deg=out_d,
            family_size=comp_size_of[nid],
        )
        layout[node.word] = coords[nid]

    for src, tgt, edge in rx_graph.weighted_edge_list():
        lbl = (
            f"-{edge.morpheme}"
            if edge.affix_type == "suffix"
            else f"{edge.morpheme}-"
        )
        kind = "cycle" if (src, tgt) in cyc_edges else edge.affix_type
        nx_graph.add_edge(
            rx_graph[src].word,
            rx_graph[tgt].word,
            morpheme=lbl,
            kind=kind,
            pos_transition=f"{edge.source_pos}→{edge.target_pos}",
            sources=edge.sources,
            width=2.4 if kind == "cycle" else 1.0,
        )

    _render_sigma(
        nx_graph,
        layout,
        out_path,
        "Stage 02 — Derivations Directed Graph (WebGL)",
        focus_words,
        node_color="pos",
        node_color_palette=_POS_PALETTE,
        node_size_range=(3, 15),
        edge_color_palette=_DERIV_EDGE_PALETTE,
        edge_size_range=(0.8, 2.5),
        edge_label="morpheme",
    )
    return rx_graph.num_nodes(), rx_graph.num_edges(), len(comps)


@dataclass(frozen=True, slots=True)
class _Inflections:
    """Row reader for ``inflections.tsv``."""

    tsv_path: Path
    source_names: tuple[str, ...]

    @classmethod
    def open(cls, tsv_path: Path) -> _Inflections:
        with tsv_path.open("r", encoding="utf-8") as handle:
            header = handle.readline().rstrip("\r\n").split("\t")
        names = tuple(
            column.removeprefix("in_")
            for column in header
            if column.startswith("in_")
        )
        return cls(tsv_path, names)

    def pairs(self) -> Iterator[tuple[str, ...]]:
        return _read_columns(self.tsv_path, ("word", "base_lemma"))

    def rows(self) -> Iterator[tuple[str, str, str]]:
        """Yield ``(word, base_lemma, sources)``."""
        flags = [f"in_{name}" for name in self.source_names]
        for word, lemma, *values in _read_columns(
            self.tsv_path, ["word", "base_lemma", *flags]
        ):
            sources = ",".join(
                name
                for value, name in zip(values, self.source_names, strict=True)
                if value == "1"
            )
            yield word, lemma, sources


def _count_lemmas(
    table: _Inflections,
    focus_words: tuple[str, ...],
) -> tuple[Counter[str], set[str]]:
    """Count forms per lemma and find lemmas of the requested words."""
    focus = {w.strip().lower() for w in focus_words if w.strip()}
    out_counts: Counter[str] = Counter()
    lemmas: set[str] = set()
    found: set[str] = set()
    for word, lemma in table.pairs():
        out_counts[lemma] += 1
        if word in focus or lemma in focus:
            found |= focus & {word, lemma}
            lemmas.add(lemma)
    for missing in sorted(focus - found):
        msg = f"--word '{missing}' not found in {table.tsv_path.name}"
        warnings.warn(msg, stacklevel=2)
    return out_counts, lemmas


def _scan_inflections_skeleton(
    table: _Inflections,
    out_counts: Counter[str],
) -> tuple[rx.PyDiGraph[str, str], list[set[int]]]:
    skel: rx.PyDiGraph[str, str] = rx.PyDiGraph()
    idx_of: dict[str, int] = {}
    for word, lemma, sources in table.rows():
        if word not in out_counts:
            continue
        u_id = idx_of.get(lemma)
        if u_id is None:
            u_id = skel.add_node(lemma)
            idx_of[lemma] = u_id
        v_id = idx_of.get(word)
        if v_id is None:
            v_id = skel.add_node(word)
            idx_of[word] = v_id
        skel.add_edge(u_id, v_id, sources)

    comps = sorted(
        (set(c) for c in rx.weakly_connected_components(skel)),
        key=lambda c: (
            -len(c),
            -sum(out_counts[skel[n]] for n in c),
            min(skel[n] for n in c),
        ),
    )
    return skel, comps


def _collect_expanded_lemmas(
    table: _Inflections,
    opts: GraphBuildOptions,
    out_counts: Counter[str],
    focus_lemmas: set[str],
    skeleton: tuple[rx.PyDiGraph[str, str], list[set[int]]],
) -> tuple[set[str], list[str], dict[str, list[tuple[str, str]]]]:
    skel, skel_comps = skeleton
    comp_of = {
        skel[n]: index for index, comp in enumerate(skel_comps) for n in comp
    }
    chosen = set(range(len(skel_comps))[: opts.expand_multilevel])
    chosen |= {comp_of[lemma] for lemma in focus_lemmas if lemma in comp_of}
    expanded = set(focus_lemmas)
    for index in chosen:
        expanded |= {skel[n] for n in skel_comps[index]}

    standalone_paradigms: list[str] = []
    for lemma, _ in out_counts.most_common():
        if len(standalone_paradigms) >= opts.top_paradigms:
            break
        if lemma not in comp_of:
            expanded.add(lemma)
            standalone_paradigms.append(lemma)
    # Requested words are drawn even beyond the top_paradigms limit.
    standalone_paradigms.extend(
        sorted(focus_lemmas - set(comp_of) - set(standalone_paradigms))
    )

    forms_by_lemma: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for word, lemma, sources in table.rows():
        if lemma in expanded:
            forms_by_lemma[lemma].append((word, sources))
    return expanded, standalone_paradigms, forms_by_lemma


def _place_star_leaves(
    lemma: str,
    center: tuple[float, float],
    leaves: list[tuple[str, str]],
    nx_graph: nx.DiGraph[str],
    layout: dict[str, tuple[float, float]],
) -> None:
    count = len(leaves)
    if count == 0:
        return
    cx, cy = center
    base_rad = 1.2 + 0.28 * math.sqrt(count)
    for rank, (word, srcs) in enumerate(leaves):
        angle = rank * _GOLDEN_ANGLE
        ring = base_rad * (0.65 + 0.55 * math.sqrt((rank + 1) / count))
        if word not in layout:
            layout[word] = (
                cx + ring * math.cos(angle),
                cy + ring * math.sin(angle),
            )
        if word not in nx_graph:
            nx_graph.add_node(word, role="form", in_deg=1, out_deg=0)
        nx_graph.add_edge(lemma, word, kind="leaf", sources=srcs, width=0.8)


def _export_inflections_webgl(
    tsv_path: Path,
    out_path: Path,
    opts: GraphBuildOptions,
) -> tuple[int, int, int]:
    table = _Inflections.open(tsv_path)
    out_counts, focus_lemmas = _count_lemmas(table, opts.focus_words)
    skel, skel_comps = _scan_inflections_skeleton(table, out_counts)
    expanded, standalone_paradigms, forms_by_lemma = _collect_expanded_lemmas(
        table,
        opts,
        out_counts,
        focus_lemmas,
        (skel, skel_comps),
    )
    cyc_edges = _cycle_edges_rx(skel)
    cyc_words = {skel[u] for edge in cyc_edges for u in edge}
    skel_words = {skel[n] for n in skel.node_indices()}

    # Combined radius list: multi-level components + standalone stars.
    radii: list[float] = []
    for comp in skel_comps:
        members = {skel[n] for n in comp}
        extra = (
            sum(len(forms_by_lemma.get(m, ())) for m in members)
            if members & expanded
            else 0
        )
        radii.append(max(1.2, 0.7 * math.sqrt(len(comp) + extra)))
    radii.extend(
        max(1.8, 0.65 * math.sqrt(out_counts[lemma] + 1))
        for lemma in standalone_paradigms
    )

    centers = _pack_rows_by_radius(radii)
    nx_graph: nx.DiGraph[str] = nx.DiGraph()
    layout: dict[str, tuple[float, float]] = {}

    for comp, rad, (cx, cy) in zip(
        skel_comps,
        radii[: len(skel_comps)],
        centers[: len(skel_comps)],
        strict=True,
    ):
        ordered = sorted(comp)
        sub = skel.subgraph(ordered)
        pos = rx.spring_layout(sub, seed=42, num_iter=_SPRING_ITERS_SMALL)
        inner_scale = min(rad * 0.55, max(0.9, 0.5 * math.sqrt(len(ordered))))
        for local_i, orig_i in enumerate(ordered):
            word = skel[orig_i]
            in_d = skel.in_degree(orig_i)
            role = (
                "cycle"
                if word in cyc_words
                else ("bridge" if in_d > 0 else "base lemma")
            )
            nx_graph.add_node(
                word,
                role=role,
                in_deg=in_d,
                out_deg=out_counts[word],
            )
            layout[word] = (
                cx + float(pos[local_i][0]) * inner_scale,
                cy + float(pos[local_i][1]) * inner_scale,
            )

    for src, tgt, srcs in skel.weighted_edge_list():
        kind = "cycle" if (src, tgt) in cyc_edges else "bridge"
        nx_graph.add_edge(
            skel[src],
            skel[tgt],
            kind=kind,
            sources=srcs,
            width=2.6 if kind == "cycle" else 1.8,
        )

    for lemma in sorted(expanded & skel_words):
        leaves = [
            (w, s)
            for w, s in forms_by_lemma.get(lemma, ())
            if w not in skel_words
        ]
        _place_star_leaves(lemma, layout[lemma], leaves, nx_graph, layout)

    offset = len(skel_comps)
    for idx, lemma in enumerate(standalone_paradigms):
        center = centers[offset + idx]
        nx_graph.add_node(
            lemma,
            role="base lemma",
            in_deg=0,
            out_deg=out_counts[lemma],
        )
        layout[lemma] = center
        _place_star_leaves(
            lemma,
            center,
            forms_by_lemma.get(lemma, []),
            nx_graph,
            layout,
        )

    _render_sigma(
        nx_graph,
        layout,
        out_path,
        "Stage 02 — Inflections Directed Graph (WebGL)",
        opts.focus_words,
        node_color="role",
        node_color_palette=_INFL_NODE_PALETTE,
        node_size_range=(2.5, 15),
        edge_color_palette=_INFL_EDGE_PALETTE,
        edge_size_range=(0.7, 2.8),
    )
    return (
        nx_graph.number_of_nodes(),
        nx_graph.number_of_edges(),
        len(skel_comps),
    )


def build_stage02_graphs(
    options: GraphBuildOptions | None = None,
) -> Stage02GraphsResult:
    """Export GPU-rendered WebGL directed graphs via ipysigma."""
    t0 = time.perf_counter()
    opts = options if options is not None else GraphBuildOptions()
    opts.output_dir.mkdir(parents=True, exist_ok=True)

    deriv_html = opts.output_dir / "derivations_graph.html"
    d_nodes, d_edges, d_families = _export_derivations_webgl(
        opts.stage02_dir / "derivations.tsv",
        deriv_html,
        opts.focus_words,
    )

    infl_html = opts.output_dir / "inflections_graph.html"
    i_nodes, i_edges, i_multi = _export_inflections_webgl(
        opts.stage02_dir / "inflections.tsv",
        infl_html,
        opts,
    )

    return Stage02GraphsResult(
        derivations_html=deriv_html,
        inflections_html=infl_html,
        derivations_nodes=d_nodes,
        derivations_edges=d_edges,
        derivations_families=d_families,
        inflections_nodes=i_nodes,
        inflections_edges=i_edges,
        inflections_multilevel_total=i_multi,
        elapsed_seconds=round(time.perf_counter() - t0, 2),
    )
