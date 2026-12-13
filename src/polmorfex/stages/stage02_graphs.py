"""Interactive directed graphs built with NetworkX and Bokeh."""

import time
from collections import Counter, defaultdict, deque
from dataclasses import dataclass
from typing import TYPE_CHECKING

import networkx as nx
from bokeh.application import Application
from bokeh.application.handlers.function import FunctionHandler
from bokeh.io import save
from bokeh.layouts import column, row
from bokeh.models import (
    ColumnDataSource,
    HoverTool,
    MultiLine,
    NodesAndLinkedEdges,
    Scatter,
    TabPanel,
    Tabs,
)
from bokeh.models.annotations import Arrow, LabelSet, VeeHead
from bokeh.models.widgets import (
    DataTable,
    RadioButtonGroup,
    Select,
    TableColumn,
    TextInput,
)
from bokeh.plotting import figure, from_networkx
from bokeh.resources import CDN, INLINE
from bokeh.server.server import Server

from polmorfex.stages.stage02_word_relations import (
    DEFAULT_OUTPUT_DIR as DEFAULT_STAGE02_DIR,
)

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from bokeh.document import Document
    from bokeh.models.layouts import Row
    from bokeh.models.plots import Plot

DEFAULT_GRAPHS_DIR = DEFAULT_STAGE02_DIR / "graphs"
DEFAULT_TOP_DERIV_TABS = 25
DEFAULT_TOP_INFL_MULTILEVEL = 20
DEFAULT_TOP_INFL_PARADIGMS = 5
DEFAULT_SERVER_PORT = 5006

_SOURCE_SHORT: tuple[str, ...] = ("meta", "sgjp", "polimorf", "nkjp1m")
_MIN_MULTI_PARENTS = 2
_MAX_TITLE_ROOTS = 3
_MAX_EDGE_LABELS = 140
_ARROW_STEM_START = 0.14
_ARROW_BACKOFF = 0.06
_ARROW_HEAD_SIZE = 9
_GRAPH_WIDTH = 940
_GRAPH_HEIGHT = 640
_TABLE_WIDTH = 420

_POS_COLORS: dict[str, str] = {
    "N": "#2563eb",
    "V": "#059669",
    "J": "#d97706",
    "R": "#7c3aed",
    "U": "#64748b",
}


@dataclass(frozen=True, slots=True)
class GraphBuildOptions:
    """Parameters controlling Bokeh directed-graph generation."""

    stage02_dir: Path = DEFAULT_STAGE02_DIR
    output_dir: Path = DEFAULT_GRAPHS_DIR
    top_deriv_components: int = DEFAULT_TOP_DERIV_TABS
    top_infl_multilevel: int = DEFAULT_TOP_INFL_MULTILEVEL
    top_infl_paradigms: int = DEFAULT_TOP_INFL_PARADIGMS
    focus_words: tuple[str, ...] = ()
    use_cdn: bool = False


@dataclass(frozen=True, slots=True)
class Stage02GraphsResult:
    """Summary of generated Bokeh directed-graph HTML files."""

    derivations_html: Path
    inflections_html: Path
    derivations_components: int
    inflections_components: int
    derivations_total_nodes: int
    derivations_total_edges: int
    inflections_multilevel_total: int
    elapsed_seconds: float


@dataclass(frozen=True, slots=True)
class _ComponentEntry:
    """Selected directed subgraph with display title and metadata."""

    title: str
    subtitle: str
    graph: nx.DiGraph[str]
    mode: str
    has_cycle: bool


def build_derivations_digraph(tsv_path: Path) -> nx.DiGraph[str]:
    """Build a directed NetworkX graph ``base_lemma -> word``."""
    graph: nx.DiGraph[str] = nx.DiGraph()
    with tsv_path.open("r", encoding="utf-8") as handle:
        handle.readline()
        for line in handle:
            word, lemma, morph, atype, src_pos, tgt_pos, sources = line.rstrip(
                "\r\n"
            ).split("\t")
            if lemma not in graph:
                graph.add_node(lemma, pos=src_pos)
            if word not in graph:
                graph.add_node(word, pos=tgt_pos)
            else:
                graph.nodes[word]["pos"] = tgt_pos
            graph.add_edge(
                lemma,
                word,
                morpheme=morph,
                affix_type=atype,
                source_pos=src_pos,
                target_pos=tgt_pos,
                sources=sources,
            )
    return graph


def _cycle_edges(subgraph: nx.DiGraph[str]) -> set[tuple[str, str]]:
    edges: set[tuple[str, str]] = set()
    for cycle in nx.simple_cycles(subgraph):
        size = len(cycle)
        for idx, node in enumerate(cycle):
            edges.add((node, cycle[(idx + 1) % size]))
    return edges


def _assign_hierarchy_layers(graph: nx.DiGraph[str]) -> None:
    roots = [n for n in graph.nodes if graph.in_degree(n) == 0]
    if not roots:
        roots = sorted(
            graph.nodes,
            key=lambda n: (-int(graph.out_degree(n)), n),
        )[:1]
    layers: dict[str, int] = dict.fromkeys(roots, 0)
    queue: deque[str] = deque(roots)
    while queue:
        cur = queue.popleft()
        next_layer = layers[cur] + 1
        for nxt in graph.successors(cur):
            if nxt not in layers:
                layers[nxt] = next_layer
                queue.append(nxt)
    for node in graph.nodes:
        graph.nodes[node]["layer"] = layers.get(node, 0)


def _compute_layout(
    graph: nx.DiGraph[str],
    layout_name: str,
) -> dict[int | str, Sequence[float]]:
    if layout_name == "hierarchical-lr":
        _assign_hierarchy_layers(graph)
        raw = nx.multipartite_layout(
            graph,
            subset_key="layer",
            align="vertical",
        )
        return {n: (float(xy[0]), float(xy[1])) for n, xy in raw.items()}
    if layout_name == "hierarchical-td":
        _assign_hierarchy_layers(graph)
        raw = nx.multipartite_layout(
            graph,
            subset_key="layer",
            align="horizontal",
        )
        return {n: (float(xy[0]), -float(xy[1])) for n, xy in raw.items()}
    if layout_name == "circular":
        raw = nx.circular_layout(graph)
        return {n: (float(xy[0]), float(xy[1])) for n, xy in raw.items()}
    raw = nx.spring_layout(graph, seed=42)
    return {n: (float(xy[0]), float(xy[1])) for n, xy in raw.items()}


def _annotate_derivation_graph(
    subgraph: nx.DiGraph[str],
) -> tuple[nx.DiGraph[str], bool]:
    styled: nx.DiGraph[str] = subgraph.copy()
    cyc_edges = _cycle_edges(styled)
    cyc_nodes = {u for edge in cyc_edges for u in edge}
    for node in styled.nodes:
        pos = str(styled.nodes[node].get("pos", "U"))
        in_deg = int(styled.in_degree(node))
        out_deg = int(styled.out_degree(node))
        is_root = in_deg == 0
        role = (
            "root"
            if is_root
            else ("multi-parent" if in_deg >= _MIN_MULTI_PARENTS else "node")
        )
        border = "#ef4444" if node in cyc_nodes else "#0f172a"
        if in_deg >= _MIN_MULTI_PARENTS and node not in cyc_nodes:
            border = "#eab308"
        styled.nodes[node]["color"] = _POS_COLORS.get(pos, "#64748b")
        styled.nodes[node]["border"] = border
        styled.nodes[node]["size"] = 20 if is_root else 14
        styled.nodes[node]["role"] = role
        styled.nodes[node]["in_deg"] = in_deg
        styled.nodes[node]["out_deg"] = out_deg
        styled.nodes[node]["pos_tag"] = pos

    for src, tgt, attrs in styled.edges(data=True):
        atype = str(attrs["affix_type"])
        morph = str(attrs["morpheme"])
        label = f"-{morph}" if atype == "suffix" else f"{morph}-"
        in_cyc = (src, tgt) in cyc_edges
        attrs["edge_label"] = label
        attrs["color"] = (
            "#ef4444"
            if in_cyc
            else ("#2563eb" if atype == "suffix" else "#d97706")
        )
        attrs["width"] = 2.5 if in_cyc else 1.5
        attrs["in_cycle"] = "yes" if in_cyc else "no"
    return styled, bool(cyc_edges)


def _annotate_inflection_graph(
    subgraph: nx.DiGraph[str],
) -> tuple[nx.DiGraph[str], bool]:
    styled: nx.DiGraph[str] = subgraph.copy()
    cyc_edges = _cycle_edges(styled)
    cyc_nodes = {u for edge in cyc_edges for u in edge}
    for node in styled.nodes:
        in_deg = int(styled.in_degree(node))
        out_deg = int(styled.out_degree(node))
        in_cyc = node in cyc_nodes
        if in_cyc:
            color, border, role, size = "#dc2626", "#7f1d1d", "cycle", 20
        elif in_deg > 0 and out_deg > 0:
            color, border, role, size = "#d97706", "#78350f", "bridge", 19
        elif out_deg > 0:
            color, border, role, size = "#2563eb", "#1e3a8a", "base lemma", 18
        else:
            color, border, role, size = "#64748b", "#334155", "form", 11
        styled.nodes[node]["color"] = color
        styled.nodes[node]["border"] = border
        styled.nodes[node]["size"] = size
        styled.nodes[node]["role"] = role
        styled.nodes[node]["in_deg"] = in_deg
        styled.nodes[node]["out_deg"] = out_deg
        styled.nodes[node]["pos_tag"] = role

    for src, tgt, attrs in styled.edges(data=True):
        in_cyc = (src, tgt) in cyc_edges
        is_bridge = styled.out_degree(tgt) > 0
        attrs["edge_label"] = ""
        attrs["color"] = (
            "#dc2626" if in_cyc else ("#d97706" if is_bridge else "#94a3b8")
        )
        attrs["width"] = 2.6 if (in_cyc or is_bridge) else 1.1
        attrs["in_cycle"] = "yes" if in_cyc else "no"
    return styled, bool(cyc_edges)


def _build_edge_table(graph: nx.DiGraph[str], mode: str) -> DataTable:
    if mode == "derivations":
        rows = sorted(graph.edges(data=True))
        source = ColumnDataSource(
            data={
                "base_lemma": [u for u, _, _ in rows],
                "word": [v for _, v, _ in rows],
                "morpheme": [str(a["edge_label"]) for _, _, a in rows],
                "pos": [
                    f"{a['source_pos']}→{a['target_pos']}" for _, _, a in rows
                ],
            }
        )
        columns = [
            TableColumn(field="base_lemma", title="Base lemma"),
            TableColumn(field="word", title="Derived word"),
            TableColumn(field="morpheme", title="Morpheme", width=85),
            TableColumn(field="pos", title="POS", width=65),
        ]
    else:
        rows = sorted(graph.edges(data=True))
        source = ColumnDataSource(
            data={
                "base_lemma": [u for u, _, _ in rows],
                "word": [v for _, v, _ in rows],
                "sources": [str(a["sources"]) for _, _, a in rows],
                "cycle": [str(a["in_cycle"]) for _, _, a in rows],
            }
        )
        columns = [
            TableColumn(field="base_lemma", title="Base lemma"),
            TableColumn(field="word", title="Inflected form"),
            TableColumn(field="sources", title="Sources"),
            TableColumn(field="cycle", title="Cycle", width=55),
        ]
    return DataTable(
        source=source,
        columns=columns,
        width=_TABLE_WIDTH,
        height=_GRAPH_HEIGHT,
        index_position=None,
        sortable=True,
    )


def _add_arrows_and_labels(
    plot: Plot,
    graph: nx.DiGraph[str],
    pos: dict[int | str, Sequence[float]],
    mode: str,
) -> None:
    xs_start: list[float] = []
    ys_start: list[float] = []
    xs_end: list[float] = []
    ys_end: list[float] = []
    mid_x: list[float] = []
    mid_y: list[float] = []
    mid_lbl: list[str] = []

    for src, tgt, attrs in graph.edges(data=True):
        x0, y0 = float(pos[src][0]), float(pos[src][1])
        x1, y1 = float(pos[tgt][0]), float(pos[tgt][1])
        dx, dy = x1 - x0, y1 - y0
        xs_start.append(x1 - dx * _ARROW_STEM_START)
        ys_start.append(y1 - dy * _ARROW_STEM_START)
        xs_end.append(x1 - dx * _ARROW_BACKOFF)
        ys_end.append(y1 - dy * _ARROW_BACKOFF)
        if mode == "derivations":
            mid_x.append((x0 + x1) / 2.0)
            mid_y.append((y0 + y1) / 2.0)
            mid_lbl.append(str(attrs.get("edge_label", "")))

    arrow_src = ColumnDataSource(
        data={
            "xs": xs_start,
            "ys": ys_start,
            "xe": xs_end,
            "ye": ys_end,
        }
    )
    plot.add_layout(
        Arrow(
            end=VeeHead(
                size=_ARROW_HEAD_SIZE,
                fill_color="#334155",
                line_color="#334155",
            ),
            x_start="xs",
            y_start="ys",
            x_end="xe",
            y_end="ye",
            source=arrow_src,
        )
    )

    node_list = list(graph.nodes)
    label_src = ColumnDataSource(
        data={
            "x": [float(pos[n][0]) for n in node_list],
            "y": [float(pos[n][1]) for n in node_list],
            "text": node_list,
        }
    )
    plot.add_layout(
        LabelSet(
            x="x",
            y="y",
            text="text",
            source=label_src,
            y_offset=9,
            text_align="center",
            text_font_size="10px",
            text_color="#0f172a",
        )
    )

    if mode == "derivations" and len(mid_lbl) <= _MAX_EDGE_LABELS:
        edge_lbl_src = ColumnDataSource(
            data={"x": mid_x, "y": mid_y, "text": mid_lbl}
        )
        plot.add_layout(
            LabelSet(
                x="x",
                y="y",
                text="text",
                source=edge_lbl_src,
                text_align="center",
                text_font_size="9px",
                text_color="#475569",
            )
        )


def build_bokeh_component_view(
    entry: _ComponentEntry,
    *,
    layout_name: str = "hierarchical-lr",
) -> Row:
    """Build a Bokeh figure and DataTable for one directed component."""
    pos = _compute_layout(entry.graph, layout_name)
    plot = figure(
        title=f"{entry.title} — {entry.subtitle}",
        width=_GRAPH_WIDTH,
        height=_GRAPH_HEIGHT,
        tools="pan,wheel_zoom,box_zoom,tap,reset,save",
        active_scroll="wheel_zoom",
    )
    plot.axis.visible = False
    plot.grid.visible = False

    renderer = from_networkx(entry.graph, pos)
    renderer.node_renderer.glyph = Scatter(
        size="size",
        fill_color="color",
        line_color="border",
        line_width=2,
    )
    renderer.node_renderer.selection_glyph = Scatter(
        size="size",
        fill_color="#facc15",
        line_color="#0f172a",
        line_width=3,
    )
    renderer.node_renderer.hover_glyph = Scatter(
        size="size",
        fill_color="#38bdf8",
        line_color="#0f172a",
        line_width=2.5,
    )
    renderer.edge_renderer.glyph = MultiLine(
        line_color="color",
        line_alpha=0.75,
        line_width="width",
    )
    renderer.edge_renderer.selection_glyph = MultiLine(
        line_color="#1d4ed8",
        line_width=3,
    )
    renderer.edge_renderer.hover_glyph = MultiLine(
        line_color="#f59e0b",
        line_width=3,
    )
    renderer.selection_policy = NodesAndLinkedEdges()
    renderer.inspection_policy = NodesAndLinkedEdges()
    plot.renderers.append(renderer)

    plot.add_tools(
        HoverTool(
            renderers=[renderer.node_renderer],
            tooltips=[
                ("Word", "@index"),
                ("Role", "@role"),
                ("Tag", "@pos_tag"),
                ("Parents (in)", "@in_deg"),
                ("Children (out)", "@out_deg"),
            ],
        )
    )
    _add_arrows_and_labels(plot, entry.graph, pos, entry.mode)
    table = _build_edge_table(entry.graph, entry.mode)
    return row(plot, table)


def _make_deriv_entry(subgraph: nx.DiGraph[str]) -> _ComponentEntry:
    styled, has_cycle = _annotate_derivation_graph(subgraph)
    roots = sorted(n for n in styled.nodes if styled.in_degree(n) == 0)
    seeds = roots[:_MAX_TITLE_ROOTS] or sorted(styled.nodes)[:2]
    title = ", ".join(seeds)
    if len(roots) > _MAX_TITLE_ROOTS:
        title += f" (+{len(roots) - _MAX_TITLE_ROOTS})"
    if has_cycle:
        title += " [cycle]"
    subtitle = (
        f"{styled.number_of_nodes()} nodes, "
        f"{styled.number_of_edges()} edges, {len(roots)} root(s)"
    )
    return _ComponentEntry(
        title=title,
        subtitle=subtitle,
        graph=styled,
        mode="derivations",
        has_cycle=has_cycle,
    )


def _select_derivation_entries(
    graph: nx.DiGraph[str],
    top_n: int,
    focus_words: tuple[str, ...],
) -> list[_ComponentEntry]:
    components = sorted(
        nx.weakly_connected_components(graph),
        key=lambda comp: (-len(comp), min(comp)),
    )
    selected_indices: list[int] = []
    seen: set[int] = set()
    focus_set = {w.strip().lower() for w in focus_words if w.strip()}
    for idx, comp in enumerate(components):
        if focus_set and (comp & focus_set):
            selected_indices.append(idx)
            seen.add(idx)
    for idx in range(min(top_n, len(components))):
        if idx not in seen:
            selected_indices.append(idx)
            seen.add(idx)
    return [
        _make_deriv_entry(graph.subgraph(components[idx]).copy())
        for idx in selected_indices
    ]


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


def _find_lemma_components(
    lemma_edges: list[tuple[str, str]],
) -> list[list[str]]:
    undir: dict[str, set[str]] = defaultdict(set)
    for src, tgt in lemma_edges:
        undir[src].add(tgt)
        undir[tgt].add(src)
    visited: set[str] = set()
    comps: list[list[str]] = []
    for node in sorted(undir):
        if node in visited:
            continue
        queue: deque[str] = deque([node])
        visited.add(node)
        comp: list[str] = []
        while queue:
            cur = queue.popleft()
            comp.append(cur)
            for nxt in undir[cur]:
                if nxt not in visited:
                    visited.add(nxt)
                    queue.append(nxt)
        comps.append(comp)
    return comps


def _resolve_focus_lemmas(
    tsv_path: Path,
    focus_set: set[str],
    known_lemmas: set[str],
) -> list[str]:
    if not focus_set:
        return []
    focus_lemmas = set(focus_set & known_lemmas)
    with tsv_path.open("r", encoding="utf-8") as handle:
        handle.readline()
        for line in handle:
            word, lemma, *_ = line.rstrip("\r\n").split("\t")
            if word in focus_set:
                focus_lemmas.add(lemma)
    return sorted(focus_lemmas)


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
    subgraph: nx.DiGraph[str],
    category: str,
) -> _ComponentEntry:
    styled, has_cycle = _annotate_inflection_graph(subgraph)
    lemmas = sorted(n for n in styled.nodes if styled.out_degree(n) > 0)
    roots = sorted(
        n
        for n in styled.nodes
        if styled.in_degree(n) == 0 and styled.out_degree(n) > 0
    )
    seeds = roots[:_MAX_TITLE_ROOTS] or lemmas[:_MAX_TITLE_ROOTS]
    title = ", ".join(seeds)
    if len(lemmas) > len(seeds):
        title += f" (+{len(lemmas) - len(seeds)})"
    if has_cycle:
        title += " [cycle]"
    subtitle = (
        f"{category} | {len(lemmas)} lemma(s), "
        f"{styled.number_of_nodes()} nodes, "
        f"{styled.number_of_edges()} edges"
    )
    return _ComponentEntry(
        title=title,
        subtitle=subtitle,
        graph=styled,
        mode="inflections",
        has_cycle=has_cycle,
    )


def _build_inflection_entries(
    tsv_path: Path,
    selected_groups: list[tuple[str, set[str]]],
    used_lemmas: set[str],
) -> list[_ComponentEntry]:
    edges_by_lemma = _collect_edges_for_lemmas(tsv_path, used_lemmas)
    entries: list[_ComponentEntry] = []
    for category, group in selected_groups:
        sub: nx.DiGraph[str] = nx.DiGraph()
        for lemma in sorted(group):
            for word, srcs in edges_by_lemma.get(lemma, ()):
                sub.add_edge(lemma, word, sources=srcs)
        if sub.number_of_edges() > 0:
            entries.append(_make_infl_entry(sub, category))
    return entries


def _select_inflection_entries(
    tsv_path: Path,
    opts: GraphBuildOptions,
) -> tuple[list[_ComponentEntry], int]:
    out_counts, lemma_edges = _scan_inflections_index(tsv_path)
    multi_comps = _find_lemma_components(lemma_edges)
    multi_comps.sort(
        key=lambda c: (-len(c), -sum(out_counts[x] for x in c), min(c))
    )
    lemma_to_multi = {
        lemma: idx for idx, comp in enumerate(multi_comps) for lemma in comp
    }

    selected_groups: list[tuple[str, set[str]]] = []
    used_lemmas: set[str] = set()

    focus_set = {w.strip().lower() for w in opts.focus_words if w.strip()}
    for lemma in _resolve_focus_lemmas(tsv_path, focus_set, set(out_counts)):
        if lemma in used_lemmas:
            continue
        if lemma in lemma_to_multi:
            group = set(multi_comps[lemma_to_multi[lemma]])
            selected_groups.append(("focus / multi-level", group))
            used_lemmas |= group
        else:
            selected_groups.append(("focus paradigm", {lemma}))
            used_lemmas.add(lemma)

    for comp in multi_comps[: opts.top_infl_multilevel]:
        group = set(comp)
        if not (group & used_lemmas):
            selected_groups.append(("multi-level", group))
            used_lemmas |= group

    added_paradigms = 0
    for lemma, _ in out_counts.most_common():
        if added_paradigms >= opts.top_infl_paradigms:
            break
        if lemma not in used_lemmas:
            selected_groups.append(("large paradigm", {lemma}))
            used_lemmas.add(lemma)
            added_paradigms += 1

    return (
        _build_inflection_entries(tsv_path, selected_groups, used_lemmas),
        len(multi_comps),
    )


def _save_tabs_html(
    entries: list[_ComponentEntry],
    out_path: Path,
    title: str,
    *,
    layout_name: str,
    use_cdn: bool,
) -> None:
    panels = [
        TabPanel(
            child=build_bokeh_component_view(entry, layout_name=layout_name),
            title=entry.title,
        )
        for entry in entries
    ]
    resources = CDN if use_cdn else INLINE
    save(
        Tabs(tabs=panels),
        filename=out_path,
        resources=resources,
        title=title,
    )


def build_stage02_graphs(
    options: GraphBuildOptions | None = None,
) -> Stage02GraphsResult:
    """Export Stage 02 directed graphs via Bokeh ``save``."""
    t0 = time.perf_counter()
    opts = options if options is not None else GraphBuildOptions()
    opts.output_dir.mkdir(parents=True, exist_ok=True)

    deriv_graph = build_derivations_digraph(
        opts.stage02_dir / "derivations.tsv"
    )
    deriv_entries = _select_derivation_entries(
        deriv_graph,
        opts.top_deriv_components,
        opts.focus_words,
    )
    deriv_html = opts.output_dir / "derivations_graph.html"
    _save_tabs_html(
        deriv_entries,
        deriv_html,
        title="Stage 02 — Derivations Directed Graphs (Bokeh + NetworkX)",
        layout_name="hierarchical-lr",
        use_cdn=opts.use_cdn,
    )

    infl_entries, total_multilevel = _select_inflection_entries(
        opts.stage02_dir / "inflections.tsv",
        opts,
    )
    infl_html = opts.output_dir / "inflections_graph.html"
    _save_tabs_html(
        infl_entries,
        infl_html,
        title="Stage 02 — Inflections Directed Graphs (Bokeh + NetworkX)",
        layout_name="spring",
        use_cdn=opts.use_cdn,
    )

    return Stage02GraphsResult(
        derivations_html=deriv_html,
        inflections_html=infl_html,
        derivations_components=len(deriv_entries),
        inflections_components=len(infl_entries),
        derivations_total_nodes=deriv_graph.number_of_nodes(),
        derivations_total_edges=deriv_graph.number_of_edges(),
        inflections_multilevel_total=total_multilevel,
        elapsed_seconds=round(time.perf_counter() - t0, 2),
    )


@dataclass(frozen=True, slots=True)
class _ServerIndex:
    """Preloaded indices backing the interactive Bokeh Server app."""

    deriv_graph: nx.DiGraph[str]
    deriv_entries: list[_ComponentEntry]
    deriv_word_to_comp: dict[str, set[str]]
    infl_path: Path
    infl_entries: list[_ComponentEntry]
    infl_counts: Counter[str]
    infl_lemma_to_comp: dict[str, set[str]]

    def entries_for(self, mode_idx: int) -> list[_ComponentEntry]:
        return self.deriv_entries if mode_idx == 0 else self.infl_entries

    def lookup_word(
        self, mode_idx: int, raw_query: str
    ) -> _ComponentEntry | None:
        query = raw_query.strip().lower()
        if not query:
            return None
        if mode_idx == 0:
            comp = self.deriv_word_to_comp.get(query)
            if comp is None:
                return None
            return _make_deriv_entry(self.deriv_graph.subgraph(comp).copy())
        lemmas = _resolve_focus_lemmas(
            self.infl_path,
            {query},
            set(self.infl_counts),
        )
        if not lemmas:
            return None
        lemma = lemmas[0]
        group = self.infl_lemma_to_comp.get(lemma, {lemma})
        built = _build_inflection_entries(
            self.infl_path,
            [("search", group)],
            group,
        )
        return built[0] if built else None


def _load_server_index(stage02_dir: Path) -> _ServerIndex:
    deriv_graph = build_derivations_digraph(stage02_dir / "derivations.tsv")
    deriv_entries = _select_derivation_entries(
        deriv_graph,
        DEFAULT_TOP_DERIV_TABS,
        (),
    )
    infl_path = stage02_dir / "inflections.tsv"
    infl_entries, _ = _select_inflection_entries(
        infl_path,
        GraphBuildOptions(stage02_dir=stage02_dir),
    )
    deriv_word_to_comp = {
        word: comp
        for comp in nx.weakly_connected_components(deriv_graph)
        for word in comp
    }
    infl_counts, infl_lemma_edges = _scan_inflections_index(infl_path)
    infl_lemma_to_comp = {
        lemma: set(comp)
        for comp in _find_lemma_components(infl_lemma_edges)
        for lemma in comp
    }
    return _ServerIndex(
        deriv_graph=deriv_graph,
        deriv_entries=deriv_entries,
        deriv_word_to_comp=deriv_word_to_comp,
        infl_path=infl_path,
        infl_entries=infl_entries,
        infl_counts=infl_counts,
        infl_lemma_to_comp=infl_lemma_to_comp,
    )


def _attach_bokeh_doc(doc: Document, index: _ServerIndex) -> None:
    doc.title = "polmorfex — Interactive Directed Graphs (Bokeh)"
    mode_toggle = RadioButtonGroup(
        labels=["Derivations", "Inflections"],
        active=0,
    )
    layout_options: list[str | tuple[object, str]] = [
        ("hierarchical-lr", "Hierarchical (Left → Right)"),
        ("hierarchical-td", "Hierarchical (Top → Down)"),
        ("spring", "Spring (Force-directed)"),
        ("circular", "Circular"),
    ]
    layout_select = Select(
        title="NetworkX Layout",
        value="hierarchical-lr",
        options=layout_options,
    )
    initial_options: list[str | tuple[object, str]] = [
        (str(idx), entry.title)
        for idx, entry in enumerate(index.deriv_entries)
    ]
    comp_select = Select(
        title="Top Components",
        value="0",
        options=initial_options,
    )
    word_input = TextInput(
        title="Jump to any word (press Enter)",
        placeholder="e.g. pisać, dom, być, abak...",
    )
    view_box = column(
        build_bokeh_component_view(
            index.deriv_entries[0],
            layout_name=layout_select.value,
        )
    )

    def _render(entry: _ComponentEntry) -> None:
        view_box.children = [
            build_bokeh_component_view(
                entry,
                layout_name=layout_select.value,
            )
        ]

    def _active_mode() -> int:
        return mode_toggle.active if mode_toggle.active is not None else 0

    def _on_mode_change(_attr: str, _old: object, _new: object) -> None:
        active = _active_mode()
        entries = index.entries_for(active)
        new_options: list[str | tuple[object, str]] = [
            (str(idx), entry.title) for idx, entry in enumerate(entries)
        ]
        comp_select.options = new_options
        comp_select.value = "0"
        layout_select.value = "hierarchical-lr" if active == 0 else "spring"
        _render(entries[0])

    def _on_select_change(_attr: str, _old: object, _new: object) -> None:
        entries = index.entries_for(_active_mode())
        idx = int(comp_select.value)
        if 0 <= idx < len(entries):
            _render(entries[idx])

    def _on_word_submit(_attr: str, _old: object, new: str) -> None:
        entry = index.lookup_word(_active_mode(), new)
        if entry is not None:
            _render(entry)

    mode_toggle.on_change("active", _on_mode_change)
    comp_select.on_change("value", _on_select_change)
    layout_select.on_change("value", _on_select_change)
    word_input.on_change("value", _on_word_submit)
    doc.add_root(
        column(
            row(mode_toggle, comp_select, layout_select, word_input),
            view_box,
        )
    )


def serve_stage02_graphs(
    stage02_dir: Path = DEFAULT_STAGE02_DIR,
    *,
    port: int = DEFAULT_SERVER_PORT,
) -> None:
    """Start a local Bokeh Server app to explore any word live."""
    index = _load_server_index(stage02_dir)
    app = Application(
        FunctionHandler(lambda doc: _attach_bokeh_doc(doc, index))
    )
    server = Server({"/": app}, port=port)
    server.start()
    server.io_loop.add_callback(server.show, "/")
    server.io_loop.start()
