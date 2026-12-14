"""Cycle detection and node placement."""

import math
from typing import TYPE_CHECKING

import rustworkx as rx

if TYPE_CHECKING:
    import networkx as nx


_TWO_NODE_COMP = 2


_SMALL_COMP_LIMIT = 25


SPRING_ITERS_SMALL = 40


_SPRING_ITERS_LARGE = 80


GOLDEN_ANGLE = math.pi * (3.0 - math.sqrt(5.0))


def cycle_edges[N, E](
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


def pack_rows_by_radius(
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


def layout_components[N, E](
    graph: rx.PyDiGraph[N, E],
    comps: list[set[int]],
) -> dict[int, tuple[float, float]]:
    """Place each component on its own non-overlapping circle."""
    radii = [max(1.0, 0.75 * math.sqrt(len(comp))) for comp in comps]
    centers = pack_rows_by_radius(radii)
    coords: dict[int, tuple[float, float]] = {}

    for comp, rad, (cx, cy) in zip(comps, radii, centers, strict=True):
        ordered = sorted(comp)
        if len(ordered) == _TWO_NODE_COMP:
            coords[ordered[0]] = (cx - 0.55, cy)
            coords[ordered[1]] = (cx + 0.55, cy)
            continue
        sub = graph.subgraph(ordered)
        iters = (
            SPRING_ITERS_SMALL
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


def place_star_leaves(
    lemma: str,
    center: tuple[float, float],
    leaves: list[tuple[str, str]],
    nx_graph: nx.DiGraph[str],
    layout: dict[str, tuple[float, float]],
) -> None:
    """Add word forms around their lemma in a sunflower pattern."""
    count = len(leaves)
    if count == 0:
        return
    cx, cy = center
    base_rad = 1.2 + 0.28 * math.sqrt(count)
    for rank, (word, srcs) in enumerate(leaves):
        angle = rank * GOLDEN_ANGLE
        ring = base_rad * (0.65 + 0.55 * math.sqrt((rank + 1) / count))
        if word not in layout:
            layout[word] = (
                cx + ring * math.cos(angle),
                cy + ring * math.sin(angle),
            )
        if word not in nx_graph:
            nx_graph.add_node(word, role="form", in_deg=1, out_deg=0)
        nx_graph.add_edge(lemma, word, kind="leaf", sources=srcs, width=0.8)
