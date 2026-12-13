"""Tests for Stage 02 interactive directed-graph HTML explorers."""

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


def test_build_derivations_digraph_preserves_direction_and_attrs(
    tmp_path: Path,
) -> None:
    """Derivations DiGraph uses base_lemma -> word direction."""
    stage02_dir = tmp_path / "stage02"
    _write_fixture_stage02(stage02_dir)

    graph = build_derivations_digraph(stage02_dir / "derivations.tsv")

    expected_nodes = 6
    expected_edges = 4
    assert graph.number_of_nodes() == expected_nodes
    assert graph.number_of_edges() == expected_edges
    assert graph.has_edge("dom", "domek")
    assert graph.has_edge("domek", "domeczek")
    assert not graph.has_edge("domek", "dom")
    assert graph.edges["dom", "domek"]["morpheme"] == "ek"
    assert graph.edges["biec", "przebiec"]["affix_type"] == "prefix"


def test_build_stage02_graphs_renders_directed_html_and_detects_cycles(
    tmp_path: Path,
) -> None:
    """Export vis-network HTML for derivations and inflection cycles."""
    stage02_dir = tmp_path / "stage02"
    _write_fixture_stage02(stage02_dir)

    res = build_stage02_graphs(
        GraphBuildOptions(
            stage02_dir=stage02_dir,
            output_dir=tmp_path / "graphs",
            top_deriv_components=10,
            top_infl_multilevel=10,
            top_infl_paradigms=10,
            focus_words=("dom",),
        )
    )

    expected_components = 2
    assert res.derivations_components == expected_components
    assert res.inflections_components == expected_components
    assert res.inflections_multilevel_total == 1
    assert res.derivations_html.is_file()
    assert res.inflections_html.is_file()

    deriv_html = res.derivations_html.read_text(encoding="utf-8")
    infl_html = res.inflections_html.read_text(encoding="utf-8")

    assert "vis-network" in deriv_html
    assert "domeczek" in deriv_html
    assert '"-eczek"' in deriv_html
    assert '"prze-"' in deriv_html

    assert "vis-network" in infl_html
    assert "abaka" in infl_html
    assert '"has_cycle": true' in infl_html
    assert '"focus_word": "dom"' in infl_html
