"""GPU-rendered WebGL directed graphs (rustworkx + ipysigma)."""

import math
import sys
import time
import warnings
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import override
from urllib.parse import urlsplit

import ipysigma
import networkx as nx
import rustworkx as rx
from ipysigma import Sigma
from ipywidgets.embed import dependency_state, embed_minimal_html

from polmorfex.stages.stage02_word_relations import (
    DEFAULT_OUTPUT_DIR as DEFAULT_STAGE02_DIR,
)

DEFAULT_GRAPHS_DIR = DEFAULT_STAGE02_DIR / "graphs"
DEFAULT_EXPAND_MULTILEVEL = 120
DEFAULT_TOP_PARADIGMS = 120
DEFAULT_SERVE_HOST = "127.0.0.1"
DEFAULT_SERVE_PORT = 8000

_SOURCE_SHORT: tuple[str, ...] = ("meta", "sgjp", "polimorf", "nkjp1m")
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


def _write_sigma_html(widget: Sigma, out_path: Path, title: str) -> None:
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

    selected = next(
        (
            w.strip().lower()
            for w in focus_words
            if w.strip().lower() in layout
        ),
        None,
    )
    title = "Stage 02 — Derivations Directed Graph (WebGL)"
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
        node_color="pos",
        node_color_palette=_POS_PALETTE,
        node_size="out_deg",
        node_size_range=(3, 15),
        edge_color="kind",
        edge_color_palette=_DERIV_EDGE_PALETTE,
        edge_size="width",
        edge_size_range=(0.8, 2.5),
        edge_label="morpheme",
        selected_node=selected,
    )
    _write_sigma_html(widget, out_path, title)
    return rx_graph.num_nodes(), rx_graph.num_edges(), len(comps)


def _format_source_flags(flags: tuple[str, str, str, str]) -> str:
    return ",".join(
        name
        for flag, name in zip(flags, _SOURCE_SHORT, strict=True)
        if flag == "1"
    )


def _scan_inflections_skeleton(
    tsv_path: Path,
) -> tuple[Counter[str], rx.PyDiGraph[str, str], list[set[int]]]:
    out_counts: Counter[str] = Counter()
    all_lemmas: set[str] = set()
    with tsv_path.open("r", encoding="utf-8") as handle:
        handle.readline()
        for line in handle:
            _, lemma, *_ = line.rstrip("\r\n").split("\t")
            out_counts[lemma] += 1
            all_lemmas.add(lemma)

    skel: rx.PyDiGraph[str, str] = rx.PyDiGraph()
    idx_of: dict[str, int] = {}
    with tsv_path.open("r", encoding="utf-8") as handle:
        handle.readline()
        for line in handle:
            word, lemma, f0, f1, f2, f3, _ = line.rstrip("\r\n").split("\t")
            if word not in all_lemmas:
                continue
            u_id = idx_of.get(lemma)
            if u_id is None:
                u_id = skel.add_node(lemma)
                idx_of[lemma] = u_id
            v_id = idx_of.get(word)
            if v_id is None:
                v_id = skel.add_node(word)
                idx_of[word] = v_id
            skel.add_edge(u_id, v_id, _format_source_flags((f0, f1, f2, f3)))

    comps = sorted(
        (set(c) for c in rx.weakly_connected_components(skel)),
        key=lambda c: (
            -len(c),
            -sum(out_counts[skel[n]] for n in c),
            min(skel[n] for n in c),
        ),
    )
    return out_counts, skel, comps


def _find_focus_lemmas(tsv_path: Path, focus_set: set[str]) -> set[str]:
    """Return lemmas of the requested words, warn about unknown ones."""
    if not focus_set:
        return set()
    lemmas: set[str] = set()
    found: set[str] = set()
    with tsv_path.open("r", encoding="utf-8") as handle:
        handle.readline()
        for line in handle:
            word, lemma, *_ = line.rstrip("\r\n").split("\t")
            if word in focus_set or lemma in focus_set:
                found |= focus_set & {word, lemma}
                lemmas.add(lemma)
    for missing in sorted(focus_set - found):
        msg = f"--word '{missing}' not found in {tsv_path.name}"
        warnings.warn(msg, stacklevel=2)
    return lemmas


def _collect_expanded_lemmas(
    tsv_path: Path,
    opts: GraphBuildOptions,
    out_counts: Counter[str],
    skel: rx.PyDiGraph[str, str],
    skel_comps: list[set[int]],
) -> tuple[set[str], list[str], dict[str, list[tuple[str, str]]]]:
    expanded: set[str] = set()
    focus_set = {w.strip().lower() for w in opts.focus_words if w.strip()}
    lemma_to_comp = {
        skel[n]: {skel[m] for m in comp} for comp in skel_comps for n in comp
    }

    focus_lemmas = _find_focus_lemmas(tsv_path, focus_set)
    for lemma in focus_lemmas:
        expanded |= lemma_to_comp.get(lemma, {lemma})

    for comp in skel_comps[: opts.expand_multilevel]:
        expanded |= {skel[n] for n in comp}

    standalone_paradigms: list[str] = []
    skel_lemmas = {skel[n] for n in skel.node_indices()}
    for lemma, _ in out_counts.most_common():
        if len(standalone_paradigms) >= opts.top_paradigms:
            break
        if lemma not in skel_lemmas:
            expanded.add(lemma)
            standalone_paradigms.append(lemma)
    # Requested words are drawn even beyond the top_paradigms limit.
    standalone_paradigms.extend(
        sorted(focus_lemmas - skel_lemmas - set(standalone_paradigms))
    )

    forms_by_lemma: dict[str, list[tuple[str, str]]] = defaultdict(list)
    with tsv_path.open("r", encoding="utf-8") as handle:
        handle.readline()
        for line in handle:
            word, lemma, f0, f1, f2, f3, _ = line.rstrip("\r\n").split("\t")
            if lemma in expanded:
                forms_by_lemma[lemma].append(
                    (word, _format_source_flags((f0, f1, f2, f3)))
                )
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
    out_counts, skel, skel_comps = _scan_inflections_skeleton(tsv_path)
    expanded, standalone_paradigms, forms_by_lemma = _collect_expanded_lemmas(
        tsv_path,
        opts,
        out_counts,
        skel,
        skel_comps,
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

    selected = next(
        (
            w.strip().lower()
            for w in opts.focus_words
            if w.strip().lower() in layout
        ),
        None,
    )
    title = "Stage 02 — Inflections Directed Graph (WebGL)"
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
        node_color="role",
        node_color_palette=_INFL_NODE_PALETTE,
        node_size="out_deg",
        node_size_range=(2.5, 15),
        edge_color="kind",
        edge_color_palette=_INFL_EDGE_PALETTE,
        edge_size="width",
        edge_size_range=(0.7, 2.8),
        selected_node=selected,
    )
    _write_sigma_html(widget, out_path, title)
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


def _ipysigma_bundle_path() -> Path:
    return Path(ipysigma.__file__).parent / "nbextension" / "index.js"


def create_graphs_server(
    directory: Path,
    *,
    host: str = DEFAULT_SERVE_HOST,
    port: int = DEFAULT_SERVE_PORT,
) -> ThreadingHTTPServer:
    """Create a localhost HTTP server serving graphs and ipysigma.js."""
    root_dir = str(directory.resolve())
    bundle_bytes = _ipysigma_bundle_path().read_bytes()

    class _GraphsHandler(SimpleHTTPRequestHandler):
        @override
        def do_GET(self) -> None:
            req_path = urlsplit(self.path).path
            if req_path == "/ipysigma.js":
                self.send_response(HTTPStatus.OK)
                self.send_header(
                    "Content-Type",
                    "application/javascript; charset=utf-8",
                )
                self.send_header("Content-Length", str(len(bundle_bytes)))
                self.send_header("Cache-Control", "public, max-age=86400")
                self.end_headers()
                self.wfile.write(bundle_bytes)
                return
            if req_path == "/favicon.ico":
                self.send_response(HTTPStatus.NO_CONTENT)
                self.end_headers()
                return
            super().do_GET()

    handler = partial(_GraphsHandler, directory=root_dir)
    return ThreadingHTTPServer((host, port), handler)


def serve_graphs_directory(
    directory: Path,
    *,
    host: str = DEFAULT_SERVE_HOST,
    port: int = DEFAULT_SERVE_PORT,
) -> None:
    """Serve exported WebGL HTML graphs over localhost HTTP."""
    with create_graphs_server(directory, host=host, port=port) as server:
        actual_port = int(server.server_address[1])
        base_url = f"http://{host}:{actual_port}"
        sys.stdout.write(
            f"Serving graphs from {directory.resolve()} at {base_url}/\n"
            f"  derivations: {base_url}/derivations_graph.html\n"
            f"  inflections: {base_url}/inflections_graph.html\n"
            "Press Ctrl+C to stop.\n"
        )
        sys.stdout.flush()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            sys.stdout.write("\nStopped graph server.\n")
