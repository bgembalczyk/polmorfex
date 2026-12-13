"""Tests for Stage 02 interactive Plotly HTML dashboards."""

from typing import TYPE_CHECKING

from polmorfex.stages.stage02_charts import (
    build_stage02_charts,
    collect_derivations_stats,
    collect_inflections_stats,
)

if TYPE_CHECKING:
    from pathlib import Path


def _write_sample_stage02(stage02_dir: Path) -> None:
    stage02_dir.mkdir(parents=True, exist_ok=True)
    (stage02_dir / "derivations.tsv").write_text(
        "word\tbase_lemma\tmorpheme\taffix_type\tsource_pos\ttarget_pos\t"
        "sources\n"
        "domek\tdom\tek\tsuffix\tN\tN\tmorphynet\n"
        "domowy\tdom\towy\tsuffix\tN\tJ\tmorphynet\n"
        "przebiec\tbiec\tprze\tprefix\tV\tV\tmorphynet\n",
        encoding="utf-8",
    )
    (stage02_dir / "inflections.tsv").write_text(
        "word\tbase_lemma\tin_metamorphosis\tin_sgjp\tin_polimorf\t"
        "in_nkjp1m\tsource_count\n"
        "domu\tdom\t0\t1\t1\t1\t3\n"
        "domowi\tdom\t0\t1\t1\t0\t2\n"
        "kotów\tkot\t0\t0\t1\t0\t1\n",
        encoding="utf-8",
    )


def test_collect_stats_aggregates_derivations_and_inflections(
    tmp_path: Path,
) -> None:
    """Stats collectors compute expected counts and alternations."""
    stage02_dir = tmp_path / "stage02"
    _write_sample_stage02(stage02_dir)

    deriv = collect_derivations_stats(stage02_dir / "derivations.tsv")
    infl = collect_inflections_stats(stage02_dir / "inflections.tsv")

    expected_pairs = 3
    expected_suffixes = 2
    assert deriv.total_pairs == expected_pairs
    assert deriv.unique_words == expected_pairs
    assert deriv.unique_base_lemmas == expected_suffixes
    assert deriv.affix_types["suffix"] == expected_suffixes
    assert deriv.affix_types["prefix"] == 1
    assert deriv.pos_transitions[("N", "N")] == 1
    assert deriv.morpheme_counts[("suffix", "ek")] == 1
    assert deriv.derivations_per_lemma["dom"] == expected_suffixes

    assert infl.total_pairs == expected_pairs
    assert infl.unique_base_lemmas == expected_suffixes
    assert infl.source_combos["sgjp + polimorf + nkjp1m"] == 1
    assert infl.source_combos["sgjp + polimorf"] == 1
    assert infl.source_combos["polimorf"] == 1
    assert infl.forms_per_lemma["dom"] == expected_suffixes
    assert infl.ending_rules["-∅ → -owi"] == 1


def test_build_stage02_charts_generates_interactive_html(
    tmp_path: Path,
) -> None:
    """Chart builder creates Plotly HTML dashboards for both tables."""
    stage02_dir = tmp_path / "stage02"
    _write_sample_stage02(stage02_dir)

    result = build_stage02_charts(
        stage02_dir=stage02_dir,
        output_dir=tmp_path / "charts",
        include_plotlyjs="cdn",
    )

    expected_pairs = 3
    assert result.derivations_pairs == expected_pairs
    assert result.inflections_pairs == expected_pairs
    assert result.derivations_html.is_file()
    assert result.inflections_html.is_file()

    deriv_html = result.derivations_html.read_text(encoding="utf-8")
    infl_html = result.inflections_html.read_text(encoding="utf-8")

    assert "Plotly.newPlot" in deriv_html
    assert "Derivations Explorer" in deriv_html
    assert "-ek" in deriv_html
    assert "prze-" in deriv_html

    assert "Plotly.newPlot" in infl_html
    assert "Inflections Explorer" in infl_html
    assert "sgjp + polimorf" in infl_html
    assert r"-\u2205 \u2192 -owi" in infl_html or "-∅ → -owi" in infl_html
