"""GPU-rendered WebGL directed graphs (rustworkx + ipysigma).

The graphs show ``derivations.tsv`` and ``inflections.tsv`` only:
ambiguous and deferred pairs of Stage 02 are not drawn.
"""

import math
import time
import warnings
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING

import networkx as nx
import rustworkx as rx

from polmorfex.stages.graph_data import Inflections, build_derivations_digraph
from polmorfex.stages.graph_layout import (
    SPRING_ITERS_SMALL,
    cycle_edges,
    layout_components,
    pack_rows_by_radius,
    place_star_leaves,
)
from polmorfex.stages.graph_render import render_sigma
from polmorfex.stages.stage02_word_relations import (
    DEFAULT_OUTPUT_DIR as DEFAULT_STAGE02_DIR,
)

if TYPE_CHECKING:
    from pathlib import Path

DEFAULT_GRAPHS_DIR = DEFAULT_STAGE02_DIR / "graphs"
DEFAULT_EXPAND_MULTILEVEL = 120
DEFAULT_TOP_PARADIGMS = 120

_MIN_MULTI_PARENTS = 2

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
    coords = layout_components(rx_graph, comps)
    cyc_edges = cycle_edges(rx_graph)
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

    render_sigma(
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


def _count_lemmas(
    table: Inflections,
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
    table: Inflections,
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
    table: Inflections,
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


def _export_inflections_webgl(
    tsv_path: Path,
    out_path: Path,
    opts: GraphBuildOptions,
) -> tuple[int, int, int]:
    table = Inflections.open(tsv_path)
    out_counts, focus_lemmas = _count_lemmas(table, opts.focus_words)
    skel, skel_comps = _scan_inflections_skeleton(table, out_counts)
    expanded, standalone_paradigms, forms_by_lemma = _collect_expanded_lemmas(
        table,
        opts,
        out_counts,
        focus_lemmas,
        (skel, skel_comps),
    )
    cyc_edges = cycle_edges(skel)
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

    centers = pack_rows_by_radius(radii)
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
        pos = rx.spring_layout(sub, seed=42, num_iter=SPRING_ITERS_SMALL)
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
        place_star_leaves(lemma, layout[lemma], leaves, nx_graph, layout)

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
        place_star_leaves(
            lemma,
            center,
            forms_by_lemma.get(lemma, []),
            nx_graph,
            layout,
        )

    render_sigma(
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
