"""Tests for Stage 02 directed graphs (rustworkx + HoloViews)."""

from typing import TYPE_CHECKING

from polmorfex.stages.stage02_graphs import (
    GraphBuildOptions,
    build_derivations_digraph,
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


def test_build_stage02_graphs_exports_holoviews_datashader_html(
    tmp_path: Path,
) -> None:
    """Export HoloViews + Datashader directed graphs for both tables."""
    stage02_dir = tmp_path / "stage02"
    _write_fixture_stage02(stage02_dir)

    res = build_stage02_graphs(
        GraphBuildOptions(
            stage02_dir=stage02_dir,
            output_dir=tmp_path / "graphs",
            focus_words=("dom", "abak"),
            use_cdn=True,
        )
    )

    expected_deriv_nodes = 6
    expected_deriv_edges = 4
    expected_infl_lemmas = 3
    expected_infl_edges = 6
    assert res.derivations_nodes == expected_deriv_nodes
    assert res.derivations_edges == expected_deriv_edges
    assert res.inflections_lemmas == expected_infl_lemmas
    assert res.inflections_edges == expected_infl_edges
    assert res.inflections_multilevel_total == 1
    assert res.derivations_html.is_file()
    assert res.inflections_html.is_file()

    deriv_html = res.derivations_html.read_text(encoding="utf-8")
    infl_html = res.inflections_html.read_text(encoding="utf-8")

    assert "Datashader" in deriv_html
    assert "domeczek" in deriv_html
    assert "-eczek" in deriv_html

    assert "Datashader" in infl_html
    assert "abaka" in infl_html
    assert "Full 4.81M Graph" in infl_html
