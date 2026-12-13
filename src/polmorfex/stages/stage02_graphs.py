"""Interactive directed-graph explorers (NetworkX + vis-network)."""

import html
import json
import time
from collections import Counter, defaultdict, deque
from dataclasses import dataclass
from typing import TYPE_CHECKING

import networkx as nx

from polmorfex.stages.stage02_word_relations import (
    DEFAULT_OUTPUT_DIR as DEFAULT_STAGE02_DIR,
)

if TYPE_CHECKING:
    from pathlib import Path

DEFAULT_GRAPHS_DIR = DEFAULT_STAGE02_DIR / "graphs"
DEFAULT_TOP_DERIV_COMPONENTS = 120
DEFAULT_TOP_INFL_MULTILEVEL = 100
DEFAULT_TOP_INFL_PARADIGMS = 20

_VIS_NETWORK_CDN = (
    "https://unpkg.com/vis-network@9.1.9/standalone/umd/vis-network.min.js"
)
_SOURCE_SHORT: tuple[str, ...] = ("meta", "sgjp", "polimorf", "nkjp1m")
_MIN_MULTI_PARENTS = 2
_HUB_OUT_DEGREE = 3
_MAX_LABEL_ROOTS = 3

_POS_COLORS: dict[str, str] = {
    "N": "#2563eb",
    "V": "#059669",
    "J": "#d97706",
    "R": "#7c3aed",
    "U": "#64748b",
}

_APP_CSS = """
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
  background: #0f172a;
  color: #e2e8f0;
  height: 100vh;
  display: grid;
  grid-template-columns: 330px 1fr;
  overflow: hidden;
}
aside {
  background: #1e293b;
  border-right: 1px solid #334155;
  display: flex;
  flex-direction: column;
  height: 100vh;
  overflow: hidden;
}
.brand {
  padding: 14px 16px 10px;
  border-bottom: 1px solid #334155;
}
.brand h1 {
  margin: 0 0 4px;
  font-size: 1.05rem;
  color: #f8fafc;
}
.brand p {
  margin: 0;
  font-size: 0.78rem;
  color: #94a3b8;
}
.controls {
  padding: 10px 14px;
  border-bottom: 1px solid #334155;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
input[type="search"], select {
  width: 100%;
  padding: 7px 10px;
  border-radius: 6px;
  border: 1px solid #475569;
  background: #0f172a;
  color: #f8fafc;
  font-size: 0.85rem;
}
.btn-row {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}
button {
  flex: 1;
  padding: 6px 8px;
  border-radius: 6px;
  border: 1px solid #475569;
  background: #334155;
  color: #f8fafc;
  font-size: 0.78rem;
  cursor: pointer;
}
button:hover { background: #475569; }
button.active {
  background: #2563eb;
  border-color: #3b82f6;
}
.comp-list {
  flex: 1;
  overflow-y: auto;
  padding: 6px 8px;
}
.comp-item {
  padding: 8px 10px;
  border-radius: 6px;
  cursor: pointer;
  margin-bottom: 4px;
  border: 1px solid transparent;
}
.comp-item:hover { background: #334155; }
.comp-item.selected {
  background: #1d4ed8;
  border-color: #60a5fa;
}
.comp-title {
  font-size: 0.86rem;
  font-weight: 600;
  color: #f8fafc;
}
.comp-meta {
  font-size: 0.74rem;
  color: #cbd5e1;
  margin-top: 2px;
}
.badge {
  display: inline-block;
  padding: 1px 5px;
  border-radius: 4px;
  font-size: 0.68rem;
  margin-left: 4px;
  background: #dc2626;
  color: #fff;
}
main {
  position: relative;
  display: flex;
  flex-direction: column;
  height: 100vh;
}
.topbar {
  padding: 10px 16px;
  background: #1e293b;
  border-bottom: 1px solid #334155;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  font-size: 0.84rem;
}
.legend {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
  font-size: 0.78rem;
  color: #cbd5e1;
}
.legend span {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}
.dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  display: inline-block;
}
#network {
  flex: 1;
  width: 100%;
  background: #0f172a;
}
.inspector {
  position: absolute;
  right: 14px;
  bottom: 14px;
  width: 310px;
  max-height: 44vh;
  overflow-y: auto;
  background: rgba(30, 41, 59, 0.96);
  border: 1px solid #475569;
  border-radius: 10px;
  padding: 12px 14px;
  font-size: 0.82rem;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.45);
}
.inspector h3 {
  margin: 0 0 6px;
  font-size: 0.95rem;
  color: #f8fafc;
}
.inspector .rel-list {
  margin: 6px 0 0;
  padding-left: 16px;
}
.inspector a {
  color: #60a5fa;
  cursor: pointer;
  text-decoration: underline;
}
"""

_APP_JS = """
const DATA = __GRAPH_DATA__;
const MODE = __GRAPH_MODE__;

const compListEl = document.getElementById("comp-list");
const searchEl = document.getElementById("search-input");
const layoutEl = document.getElementById("layout-select");
const filterEl = document.getElementById("filter-select");
const physicsBtn = document.getElementById("btn-physics");
const fitBtn = document.getElementById("btn-fit");
const headerInfoEl = document.getElementById("header-info");
const inspectorEl = document.getElementById("inspector");
const container = document.getElementById("network");

let network = null;
let currentCompIdx = 0;
let physicsEnabled = true;

const wordIndex = new Map();
DATA.components.forEach((comp, idx) => {
  comp.nodes.forEach((n) => {
    if (!wordIndex.has(n.id)) {
      wordIndex.set(n.id, idx);
    }
  });
});

function renderCompList(query) {
  const q = (query || "").trim().toLowerCase();
  compListEl.innerHTML = "";
  DATA.components.forEach((comp, idx) => {
    const matches = !q
      || comp.title.toLowerCase().includes(q)
      || comp.nodes.some((n) => n.id.includes(q));
    if (!matches) return;
    const div = document.createElement("div");
    div.className = "comp-item" + (idx === currentCompIdx ? " selected" : "");
    const cycleBadge = comp.has_cycle
      ? '<span class="badge">cycle</span>'
      : "";
    div.innerHTML =
      `<div class="comp-title">${escapeHtml(comp.title)}${cycleBadge}</div>`
      + `<div class="comp-meta">${escapeHtml(comp.meta)}</div>`;
    div.onclick = () => {
      loadComponent(idx, q || null);
    };
    compListEl.appendChild(div);
  });
}

function escapeHtml(text) {
  const d = document.createElement("div");
  d.textContent = text;
  return d.innerHTML;
}

function buildOptions(layoutMode) {
  const isHier = layoutMode !== "force";
  return {
    autoResize: true,
    interaction: {
      hover: true,
      navigationButtons: true,
      keyboard: true,
      tooltipDelay: 120,
    },
    layout: isHier
      ? {
          hierarchical: {
            enabled: true,
            direction: layoutMode === "hier-lr" ? "LR" : "UD",
            sortMethod: "directed",
            levelSeparation: 115,
            nodeSpacing: 130,
            treeSpacing: 160,
          },
        }
      : { hierarchical: { enabled: false }, improvedLayout: true },
    physics: {
      enabled: physicsEnabled && !isHier,
      stabilization: { iterations: 180 },
      barnesHut: {
        gravitationalConstant: -4200,
        springLength: 130,
        springConstant: 0.04,
      },
    },
    nodes: {
      shape: "box",
      margin: 7,
      font: { color: "#f8fafc", size: 14, face: "system-ui, sans-serif" },
      borderWidth: 2,
      shadow: true,
    },
    edges: {
      arrows: { to: { enabled: true, scaleFactor: 0.85 } },
      font: {
        color: "#cbd5e1",
        size: 11,
        strokeWidth: 3,
        strokeColor: "#0f172a",
        align: "middle",
      },
      smooth: { type: "dynamic" },
    },
  };
}

function filterComponent(comp) {
  const mode = filterEl.value;
  if (mode === "all") {
    return { nodes: comp.nodes, edges: comp.edges };
  }
  if (MODE === "derivations") {
    const edges = comp.edges.filter((e) => e.affix_type === mode);
    const keep = new Set();
    edges.forEach((e) => { keep.add(e.from); keep.add(e.to); });
    const nodes = comp.nodes.filter((n) => keep.has(n.id));
    return { nodes, edges };
  }
  if (mode === "skeleton") {
    const keep = new Set(
      comp.nodes.filter((n) => n.out_degree > 0 || n.in_cycle).map((n) => n.id)
    );
    const edges = comp.edges.filter(
      (e) => keep.has(e.from) && keep.has(e.to)
    );
    const nodes = comp.nodes.filter((n) => keep.has(n.id));
    return { nodes, edges };
  }
  return { nodes: comp.nodes, edges: comp.edges };
}

function showInspector(comp, nodeId) {
  if (!nodeId) {
    inspectorEl.innerHTML =
      `<h3>${escapeHtml(comp.title)}</h3>`
      + `<div>${escapeHtml(comp.meta)}</div>`
      + `<div style="margin-top:6px;color:#94a3b8">`
      + `Click any node to inspect incoming and outgoing edges.</div>`;
    return;
  }
  const node = comp.nodes.find((n) => n.id === nodeId);
  if (!node) return;
  const incoming = comp.edges.filter((e) => e.to === nodeId);
  const outgoing = comp.edges.filter((e) => e.from === nodeId);
  const renderLinks = (list, key) => {
    if (!list.length) return "<em>none</em>";
    return '<ul class="rel-list">'
      + list.slice(0, 30).map((e) => {
          const other = e[key];
          const tag = e.label ? ` [${escapeHtml(e.label)}]` : "";
          return `<li><a data-jump="${escapeHtml(other)}">`
            + `${escapeHtml(other)}</a>${tag}</li>`;
        }).join("")
      + (list.length > 30 ? `<li>… +${list.length - 30} more</li>` : "")
      + "</ul>";
  };
  inspectorEl.innerHTML =
    `<h3>${escapeHtml(node.id)}</h3>`
    + `<div>${escapeHtml(node.detail)}</div>`
    + `<div style="margin-top:8px"><strong>Parents (← ${incoming.length}):`
    + `</strong>${renderLinks(incoming, "from")}</div>`
    + `<div style="margin-top:8px"><strong>Children (→ ${outgoing.length}):`
    + `</strong>${renderLinks(outgoing, "to")}</div>`;
  inspectorEl.querySelectorAll("a[data-jump]").forEach((el) => {
    el.onclick = () => {
      const target = el.getAttribute("data-jump");
      if (network && target) {
        network.selectNodes([target]);
        network.focus(target, { scale: 1.2, animation: true });
        showInspector(comp, target);
      }
    };
  });
}

function loadComponent(idx, focusQuery) {
  currentCompIdx = idx;
  const comp = DATA.components[idx];
  renderCompList(searchEl.value);
  const filtered = filterComponent(comp);
  headerInfoEl.textContent =
    `${comp.title} — showing ${filtered.nodes.length} nodes, `
    + `${filtered.edges.length} directed edges`;
  const data = {
    nodes: new vis.DataSet(filtered.nodes),
    edges: new vis.DataSet(filtered.edges),
  };
  if (network) {
    network.destroy();
  }
  network = new vis.Network(container, data, buildOptions(layoutEl.value));
  network.on("click", (params) => {
    showInspector(comp, params.nodes.length ? params.nodes[0] : null);
  });
  showInspector(comp, null);
  if (focusQuery) {
    const exact = filtered.nodes.find((n) => n.id === focusQuery)
      || filtered.nodes.find((n) => n.id.includes(focusQuery));
    if (exact) {
      network.once("afterDrawing", () => {
        network.selectNodes([exact.id]);
        network.focus(exact.id, { scale: 1.15, animation: true });
        showInspector(comp, exact.id);
      });
    }
  }
}

searchEl.addEventListener("input", () => {
  renderCompList(searchEl.value);
});
searchEl.addEventListener("keydown", (ev) => {
  if (ev.key === "Enter") {
    const q = searchEl.value.trim().toLowerCase();
    if (wordIndex.has(q)) {
      loadComponent(wordIndex.get(q), q);
    }
  }
});
layoutEl.addEventListener("change", () => loadComponent(currentCompIdx, null));
filterEl.addEventListener("change", () => loadComponent(currentCompIdx, null));
physicsBtn.addEventListener("click", () => {
  physicsEnabled = !physicsEnabled;
  physicsBtn.classList.toggle("active", physicsEnabled);
  physicsBtn.textContent = physicsEnabled ? "Physics: ON" : "Physics: OFF";
  if (network) {
    network.setOptions({ physics: { enabled: physicsEnabled } });
  }
});
fitBtn.addEventListener("click", () => {
  if (network) network.fit({ animation: true });
});

if (DATA.components.length > 0) {
  loadComponent(0, DATA.focus_word || null);
} else {
  headerInfoEl.textContent = "No graph components available.";
}
"""


@dataclass(frozen=True, slots=True)
class GraphBuildOptions:
    """Parameters controlling Stage 02 directed-graph generation."""

    stage02_dir: Path = DEFAULT_STAGE02_DIR
    output_dir: Path = DEFAULT_GRAPHS_DIR
    top_deriv_components: int = DEFAULT_TOP_DERIV_COMPONENTS
    top_infl_multilevel: int = DEFAULT_TOP_INFL_MULTILEVEL
    top_infl_paradigms: int = DEFAULT_TOP_INFL_PARADIGMS
    focus_words: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Stage02GraphsResult:
    """Summary of generated directed-graph HTML explorers."""

    derivations_html: Path
    inflections_html: Path
    derivations_components: int
    inflections_components: int
    derivations_total_nodes: int
    derivations_total_edges: int
    inflections_multilevel_total: int
    elapsed_seconds: float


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


def _serialize_deriv_component(
    subgraph: nx.DiGraph[str],
) -> dict[str, object]:
    cyc_edges = _cycle_edges(subgraph)
    cyc_nodes = {u for edge in cyc_edges for u in edge}
    roots = sorted(n for n in subgraph.nodes if subgraph.in_degree(n) == 0)
    title_roots = roots[:_MAX_LABEL_ROOTS] if roots else sorted(subgraph)[:2]
    title = ", ".join(title_roots)
    if len(roots) > _MAX_LABEL_ROOTS:
        title += f" (+{len(roots) - _MAX_LABEL_ROOTS})"

    nodes_payload: list[dict[str, object]] = []
    for node in sorted(subgraph.nodes):
        pos = str(subgraph.nodes[node].get("pos", "U"))
        in_deg = int(subgraph.in_degree(node))
        out_deg = int(subgraph.out_degree(node))
        base_color = _POS_COLORS.get(pos, "#64748b")
        is_root = in_deg == 0
        border = "#ef4444" if node in cyc_nodes else "#f8fafc"
        if not is_root and node not in cyc_nodes:
            border = "#94a3b8" if in_deg < _MIN_MULTI_PARENTS else "#facc15"
        role = (
            "root"
            if is_root
            else ("multi-parent" if in_deg >= _MIN_MULTI_PARENTS else "node")
        )
        nodes_payload.append(
            {
                "id": node,
                "label": node,
                "pos": pos,
                "in_degree": in_deg,
                "out_degree": out_deg,
                "in_cycle": node in cyc_nodes,
                "color": {
                    "background": base_color,
                    "border": border,
                    "highlight": {
                        "background": base_color,
                        "border": "#ffffff",
                    },
                },
                "borderWidth": 3 if (is_root or node in cyc_nodes) else 1.5,
                "detail": (
                    f"POS: {pos} | role: {role} | in: {in_deg}, out: {out_deg}"
                ),
                "title": f"{node} ({pos}) — in={in_deg}, out={out_deg}",
            }
        )

    edges_payload: list[dict[str, object]] = []
    for src, tgt, attrs in sorted(subgraph.edges(data=True)):
        morph = str(attrs["morpheme"])
        atype = str(attrs["affix_type"])
        label = f"-{morph}" if atype == "suffix" else f"{morph}-"
        in_cyc = (src, tgt) in cyc_edges
        color = (
            "#ef4444"
            if in_cyc
            else ("#60a5fa" if atype == "suffix" else "#fb923c")
        )
        edges_payload.append(
            {
                "from": src,
                "to": tgt,
                "label": label,
                "affix_type": atype,
                "color": {"color": color, "highlight": "#ffffff"},
                "width": 2.5 if in_cyc else 1.5,
                "title": (
                    f"{src} ({attrs['source_pos']}) → "
                    f"{tgt} ({attrs['target_pos']}) | "
                    f"{atype}: {label} ({attrs['sources']})"
                ),
            }
        )

    return {
        "title": title,
        "meta": (
            f"{subgraph.number_of_nodes()} nodes · "
            f"{subgraph.number_of_edges()} edges · "
            f"{len(roots)} root(s)"
        ),
        "has_cycle": bool(cyc_edges),
        "nodes": nodes_payload,
        "edges": edges_payload,
    }


def _select_derivation_components(
    graph: nx.DiGraph[str],
    top_n: int,
    focus_words: tuple[str, ...],
) -> list[dict[str, object]]:
    components = sorted(
        nx.weakly_connected_components(graph),
        key=lambda comp: (-len(comp), min(comp)),
    )
    selected_indices: list[int] = []
    seen: set[int] = set()
    focus_set = {w.strip().lower() for w in focus_words if w.strip()}

    if focus_set:
        for idx, comp in enumerate(components):
            if comp & focus_set:
                selected_indices.append(idx)
                seen.add(idx)

    for idx in range(min(top_n, len(components))):
        if idx not in seen:
            selected_indices.append(idx)
            seen.add(idx)

    return [
        _serialize_deriv_component(graph.subgraph(components[idx]).copy())
        for idx in selected_indices
    ]


def _format_source_flags(flags: tuple[str, str, str, str]) -> str:
    return ",".join(
        name
        for flag, name in zip(flags, _SOURCE_SHORT, strict=True)
        if flag == "1"
    )


def _serialize_infl_component(
    subgraph: nx.DiGraph[str],
    category: str,
) -> dict[str, object]:
    cyc_edges = _cycle_edges(subgraph)
    cyc_nodes = {u for edge in cyc_edges for u in edge}
    lemmas = sorted(n for n in subgraph.nodes if subgraph.out_degree(n) > 0)
    roots = sorted(
        n
        for n in subgraph.nodes
        if subgraph.in_degree(n) == 0 and subgraph.out_degree(n) > 0
    )
    title_seeds = roots[:_MAX_LABEL_ROOTS] or lemmas[:_MAX_LABEL_ROOTS]
    title = ", ".join(title_seeds)
    if len(lemmas) > len(title_seeds):
        title += f" (+{len(lemmas) - len(title_seeds)} lemmas)"

    nodes_payload: list[dict[str, object]] = []
    for node in sorted(subgraph.nodes):
        in_deg = int(subgraph.in_degree(node))
        out_deg = int(subgraph.out_degree(node))
        in_cyc = node in cyc_nodes
        if in_cyc:
            bg, border, role = "#dc2626", "#fecaca", "cycle lemma"
        elif in_deg > 0 and out_deg > 0:
            bg, border, role = "#d97706", "#fde68a", "bridge (form & lemma)"
        elif out_deg > 0:
            bg, border, role = "#2563eb", "#bfdbfe", "base lemma"
        else:
            bg, border, role = "#334155", "#64748b", "inflected form"
        nodes_payload.append(
            {
                "id": node,
                "label": node,
                "in_degree": in_deg,
                "out_degree": out_deg,
                "in_cycle": in_cyc,
                "color": {
                    "background": bg,
                    "border": border,
                    "highlight": {"background": bg, "border": "#ffffff"},
                },
                "borderWidth": 3 if (out_deg > 0 or in_cyc) else 1,
                "detail": (f"role: {role} | in: {in_deg}, out: {out_deg}"),
                "title": f"{node} ({role}) — in={in_deg}, out={out_deg}",
            }
        )

    edges_payload: list[dict[str, object]] = []
    for src, tgt, attrs in sorted(subgraph.edges(data=True)):
        in_cyc = (src, tgt) in cyc_edges
        is_bridge = subgraph.out_degree(tgt) > 0
        color = (
            "#ef4444" if in_cyc else ("#fb923c" if is_bridge else "#64748b")
        )
        src_text = str(attrs["sources"])
        edges_payload.append(
            {
                "from": src,
                "to": tgt,
                "label": "",
                "color": {"color": color, "highlight": "#ffffff"},
                "width": 2.5 if (in_cyc or is_bridge) else 1.2,
                "title": f"{src} → {tgt} ({src_text})",
            }
        )

    return {
        "title": title,
        "meta": (
            f"{category} · {len(lemmas)} lemma(s) · "
            f"{subgraph.number_of_nodes()} nodes · "
            f"{subgraph.number_of_edges()} edges"
        ),
        "has_cycle": bool(cyc_edges),
        "nodes": nodes_payload,
        "edges": edges_payload,
    }


def _scan_inflections_index(
    tsv_path: Path,
) -> tuple[Counter[str], list[tuple[str, str]], dict[str, str]]:
    out_counts: Counter[str] = Counter()
    all_lemmas: set[str] = set()
    with tsv_path.open("r", encoding="utf-8") as handle:
        handle.readline()
        for line in handle:
            _, lemma, *_ = line.rstrip("\r\n").split("\t")
            out_counts[lemma] += 1
            all_lemmas.add(lemma)

    lemma_edges: list[tuple[str, str]] = []
    word_to_lemma: dict[str, str] = {}
    with tsv_path.open("r", encoding="utf-8") as handle:
        handle.readline()
        for line in handle:
            word, lemma, *_ = line.rstrip("\r\n").split("\t")
            if word in all_lemmas:
                lemma_edges.append((lemma, word))
                word_to_lemma[word] = lemma
    return out_counts, lemma_edges, word_to_lemma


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


def _serialize_selected_inflections(
    tsv_path: Path,
    selected_groups: list[tuple[str, set[str]]],
    used_lemmas: set[str],
) -> list[dict[str, object]]:
    edges_by_lemma = _collect_edges_for_lemmas(tsv_path, used_lemmas)
    serialized: list[dict[str, object]] = []
    for category, group in selected_groups:
        sub: nx.DiGraph[str] = nx.DiGraph()
        for lemma in sorted(group):
            for word, srcs in edges_by_lemma.get(lemma, ()):
                sub.add_edge(lemma, word, sources=srcs)
        if sub.number_of_edges() > 0:
            serialized.append(_serialize_infl_component(sub, category))
    return serialized


def _select_inflection_components(
    tsv_path: Path,
    opts: GraphBuildOptions,
) -> tuple[list[dict[str, object]], int]:
    out_counts, lemma_edges, _ = _scan_inflections_index(tsv_path)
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
        _serialize_selected_inflections(
            tsv_path,
            selected_groups,
            used_lemmas,
        ),
        len(multi_comps),
    )


@dataclass(frozen=True, slots=True)
class _GraphPageSpec:
    """Presentation metadata for a rendered vis-network HTML page."""

    title: str
    subtitle: str
    mode: str
    legend_items: list[tuple[str, str]]
    filter_options: list[tuple[str, str]]


def _render_graph_html(
    spec: _GraphPageSpec,
    payload: dict[str, object],
) -> str:
    legend_html = "".join(
        f'<span><i class="dot" style="background:{color}"></i>'
        f"{html.escape(label)}</span>"
        for color, label in spec.legend_items
    )
    filters_html = "".join(
        f'<option value="{html.escape(val)}">{html.escape(lbl)}</option>'
        for val, lbl in spec.filter_options
    )
    safe_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    script = _APP_JS.replace("__GRAPH_DATA__", safe_json).replace(
        "__GRAPH_MODE__",
        json.dumps(spec.mode),
    )
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" '
        'content="width=device-width, initial-scale=1">\n'
        f"<title>{html.escape(spec.title)}</title>\n"
        f'<script src="{_VIS_NETWORK_CDN}"></script>\n'
        f"<style>{_APP_CSS}</style>\n"
        "</head>\n"
        "<body>\n"
        "<aside>\n"
        '  <div class="brand">\n'
        f"    <h1>{html.escape(spec.title)}</h1>\n"
        f"    <p>{html.escape(spec.subtitle)}</p>\n"
        "  </div>\n"
        '  <div class="controls">\n'
        '    <input id="search-input" type="search" '
        'placeholder="Search word or root (Enter to jump)...">\n'
        '    <select id="layout-select">\n'
        '      <option value="hier-ud">Layout: Hierarchical (Top → Down)'
        "</option>\n"
        '      <option value="hier-lr">Layout: Hierarchical (Left → Right)'
        "</option>\n"
        '      <option value="force">Layout: Force-directed (Physics)'
        "</option>\n"
        "    </select>\n"
        f'    <select id="filter-select">{filters_html}</select>\n'
        '    <div class="btn-row">\n'
        '      <button id="btn-physics" class="active">Physics: ON</button>\n'
        '      <button id="btn-fit">Fit View</button>\n'
        "    </div>\n"
        "  </div>\n"
        '  <div id="comp-list" class="comp-list"></div>\n'
        "</aside>\n"
        "<main>\n"
        '  <div class="topbar">\n'
        '    <div id="header-info">Loading graph...</div>\n'
        f'    <div class="legend">{legend_html}</div>\n'
        "  </div>\n"
        '  <div id="network"></div>\n'
        '  <div id="inspector" class="inspector"></div>\n'
        "</main>\n"
        f"<script>{script}</script>\n"
        "</body>\n"
        "</html>\n"
    )


def build_stage02_graphs(
    options: GraphBuildOptions | None = None,
) -> Stage02GraphsResult:
    """Generate directed-graph HTML explorers for Stage 02 tables."""
    t0 = time.perf_counter()
    opts = options if options is not None else GraphBuildOptions()
    opts.output_dir.mkdir(parents=True, exist_ok=True)
    focus_word = (
        opts.focus_words[0].strip().lower() if opts.focus_words else ""
    )

    deriv_graph = build_derivations_digraph(
        opts.stage02_dir / "derivations.tsv"
    )
    deriv_comps = _select_derivation_components(
        deriv_graph,
        opts.top_deriv_components,
        opts.focus_words,
    )
    deriv_html_path = opts.output_dir / "derivations_graph.html"
    deriv_html_path.write_text(
        _render_graph_html(
            _GraphPageSpec(
                title="Derivations Directed Graph",
                subtitle=(
                    f"{deriv_graph.number_of_nodes():,} nodes · "
                    f"{deriv_graph.number_of_edges():,} edges · "
                    f"showing {len(deriv_comps)} components"
                ),
                mode="derivations",
                legend_items=[
                    ("#2563eb", "Noun (N)"),
                    ("#059669", "Verb (V)"),
                    ("#d97706", "Adj (J)"),
                    ("#7c3aed", "Adv (R)"),
                    ("#60a5fa", "Suffix edge"),
                    ("#fb923c", "Prefix edge"),
                    ("#ef4444", "Cycle"),
                ],
                filter_options=[
                    ("all", "Filter: All affixes"),
                    ("suffix", "Filter: Suffixes only"),
                    ("prefix", "Filter: Prefixes only"),
                ],
            ),
            {"components": deriv_comps, "focus_word": focus_word},
        ),
        encoding="utf-8",
        newline="\n",
    )

    infl_comps, total_multilevel = _select_inflection_components(
        opts.stage02_dir / "inflections.tsv",
        opts,
    )
    infl_html_path = opts.output_dir / "inflections_graph.html"
    infl_html_path.write_text(
        _render_graph_html(
            _GraphPageSpec(
                title="Inflections Directed Graph",
                subtitle=(
                    f"{total_multilevel:,} multi-level components · "
                    f"showing {len(infl_comps)} components"
                ),
                mode="inflections",
                legend_items=[
                    ("#2563eb", "Base lemma"),
                    ("#d97706", "Bridge (form & lemma)"),
                    ("#dc2626", "Cycle (a ↔ b)"),
                    ("#334155", "Inflected form"),
                ],
                filter_options=[
                    ("all", "View: All forms"),
                    ("skeleton", "View: Lemmas & cycles only"),
                ],
            ),
            {"components": infl_comps, "focus_word": focus_word},
        ),
        encoding="utf-8",
        newline="\n",
    )

    return Stage02GraphsResult(
        derivations_html=deriv_html_path,
        inflections_html=infl_html_path,
        derivations_components=len(deriv_comps),
        inflections_components=len(infl_comps),
        derivations_total_nodes=deriv_graph.number_of_nodes(),
        derivations_total_edges=deriv_graph.number_of_edges(),
        inflections_multilevel_total=total_multilevel,
        elapsed_seconds=round(time.perf_counter() - t0, 2),
    )
