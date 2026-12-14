"""Tests for Stage 02 WebGL directed graphs (rustworkx + ipysigma)."""

import http.client
import json
import re
import threading
from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest

from polmorfex.stages.graph_data import build_derivations_digraph
from polmorfex.stages.graphs_server import create_graphs_server
from polmorfex.stages.stage02_graphs import (
    GraphBuildOptions,
    build_stage02_graphs,
)

if TYPE_CHECKING:
    from pathlib import Path


def _write_fixture_stage02(stage02_dir: Path) -> None:
    stage02_dir.mkdir(parents=True, exist_ok=True)
    (stage02_dir / "derivations.tsv").write_text(
        "word\tbase_lemma\tmorpheme\taffix_type\tsource_pos\ttarget_pos\t"
        "sources\n"
        "domek\tdom\tek\tsuffix\tN\tN\tmorphynet\n"
        "domeczek\tdomek\teczek\tsuffix\tN\tN\tmorphynet\n"
        "domowy\tdom\towy\tsuffix\tN\tJ\tmorphynet\n"
        "przebiec\tbiec\tprze\tprefix\tV\tV\tmorphynet\n",
        encoding="utf-8",
    )
    (stage02_dir / "inflections.tsv").write_text(
        "word\tbase_lemma\tin_metamorphosis\tin_sgjp\tin_polimorf\t"
        "in_nkjp1m\tsource_count\n"
        "abaka\tabak\t0\t1\t1\t0\t2\n"
        "abak\tabaka\t0\t1\t1\t0\t2\n"
        "abakiem\tabak\t0\t1\t1\t0\t2\n"
        "abace\tabaka\t0\t1\t1\t0\t2\n"
        "domu\tdom\t0\t1\t1\t1\t3\n"
        "domowi\tdom\t0\t1\t1\t0\t2\n",
        encoding="utf-8",
    )


def test_build_derivations_digraph_uses_rustworkx_direction(
    tmp_path: Path,
) -> None:
    """Derivations PyDiGraph uses base_lemma -> word direction."""
    stage02_dir = tmp_path / "stage02"
    _write_fixture_stage02(stage02_dir)

    graph = build_derivations_digraph(stage02_dir / "derivations.tsv")

    expected_nodes = 6
    expected_edges = 4
    assert graph.num_nodes() == expected_nodes
    assert graph.num_edges() == expected_edges

    idx_of = {graph[n].word: n for n in graph.node_indices()}
    assert graph.has_edge(idx_of["dom"], idx_of["domek"])
    assert graph.has_edge(idx_of["domek"], idx_of["domeczek"])
    assert not graph.has_edge(idx_of["domek"], idx_of["dom"])
    assert graph.get_edge_data(idx_of["dom"], idx_of["domek"]).morpheme == "ek"
    assert (
        graph.get_edge_data(idx_of["biec"], idx_of["przebiec"]).affix_type
        == "prefix"
    )


def test_build_stage02_graphs_exports_ipysigma_webgl_html(
    tmp_path: Path,
) -> None:
    """Export ipysigma WebGL HTML for derivations and cycles."""
    stage02_dir = tmp_path / "stage02"
    _write_fixture_stage02(stage02_dir)

    res = build_stage02_graphs(
        GraphBuildOptions(
            stage02_dir=stage02_dir,
            output_dir=tmp_path / "graphs",
            expand_multilevel=10,
            top_paradigms=10,
            focus_words=("dom",),
        )
    )

    expected_deriv_nodes = 6
    expected_deriv_edges = 4
    expected_deriv_families = 2
    expected_infl_nodes = 7
    expected_infl_edges = 6
    assert res.derivations_nodes == expected_deriv_nodes
    assert res.derivations_edges == expected_deriv_edges
    assert res.derivations_families == expected_deriv_families
    assert res.inflections_nodes == expected_infl_nodes
    assert res.inflections_edges == expected_infl_edges
    assert res.inflections_multilevel_total == 1
    assert res.derivations_html.is_file()
    assert res.inflections_html.is_file()

    deriv_html = res.derivations_html.read_text(encoding="utf-8")
    infl_html = res.inflections_html.read_text(encoding="utf-8")

    assert "sigma" in deriv_html.lower()
    assert "domeczek" in deriv_html
    assert "-eczek" in deriv_html
    assert "prze-" in deriv_html

    assert "sigma" in infl_html.lower()
    assert "abaka" in infl_html
    assert "cycle" in infl_html
    assert "domeczek" not in infl_html

    pattern = (
        r'<script type="application/vnd\.jupyter\.widget-state\+json">'
        r"(.*?)</script>"
    )
    infl_match = re.search(pattern, infl_html, re.DOTALL)
    assert infl_match is not None
    infl_state = json.loads(infl_match.group(1))
    assert len(infl_state["state"]) == 1
    model_state = next(iter(infl_state["state"].values()))["state"]
    sample_pos = model_state["layout"]["abaka"]
    assert isinstance(sample_pos, dict)
    assert isinstance(sample_pos["x"], int | float)
    assert isinstance(sample_pos["y"], int | float)


def test_create_graphs_server_serves_exported_html(tmp_path: Path) -> None:
    """Localhost HTTP server serves HTML, ipysigma.js, and favicon."""
    (tmp_path / "derivations_graph.html").write_text(
        "<!doctype html><title>test</title>",
        encoding="utf-8",
    )

    with create_graphs_server(tmp_path, port=0) as server:
        port = int(server.server_address[1])
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            try:
                conn.request("GET", "/derivations_graph.html")
                html_resp = conn.getresponse()
                html_body = html_resp.read().decode("utf-8")

                conn.request("GET", "/ipysigma.js")
                js_resp = conn.getresponse()
                js_type = js_resp.getheader("Content-Type", "")
                js_body = js_resp.read().decode("utf-8")

                conn.request("GET", "/favicon.ico")
                fav_resp = conn.getresponse()
                fav_resp.read()
            finally:
                conn.close()
        finally:
            server.shutdown()
            thread.join(timeout=5)

    assert html_resp.status == HTTPStatus.OK
    assert "<title>test</title>" in html_body
    assert js_resp.status == HTTPStatus.OK
    assert "javascript" in js_type
    assert "SigmaModel" in js_body
    assert fav_resp.status == HTTPStatus.NO_CONTENT


def test_focus_word_is_drawn_beyond_paradigm_limit(tmp_path: Path) -> None:
    """``--word`` shows a form whose paradigm is outside the top N."""
    stage02_dir = tmp_path / "stage02"
    _write_fixture_stage02(stage02_dir)

    with pytest.warns(UserWarning, match="nieznane"):
        res = build_stage02_graphs(
            GraphBuildOptions(
                stage02_dir=stage02_dir,
                output_dir=tmp_path / "graphs",
                top_paradigms=0,
                focus_words=("domu", "nieznane"),
            )
        )

    assert "domu" in res.inflections_html.read_text(encoding="utf-8")


def test_node_pos_does_not_depend_on_row_order(tmp_path: Path) -> None:
    """A word's own POS wins whatever the row order."""
    header = (
        "word\tbase_lemma\tmorpheme\taffix_type\tsource_pos\t"
        "target_pos\tsources\n"
    )
    rows = [
        "badany\tbadać\tany\tsuffix\tV\tJ\tmorphynet\n",
        "badanie\tbadany\tie\tsuffix\tN\tN\tmorphynet\n",
    ]
    seen = []
    for order in (rows, rows[::-1]):
        path = tmp_path / "derivations.tsv"
        path.write_text(header + "".join(order), encoding="utf-8")
        graph = build_derivations_digraph(path)
        seen.append(
            {graph[n].word: graph[n].pos for n in graph.node_indices()}
        )

    assert seen[0] == seen[1]
    assert seen[0]["badany"] == "J"
