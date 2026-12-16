"""Tests for Stage 03c inflectional segmentation and propagation."""

from typing import TYPE_CHECKING

import yaml

from polmorfex.stages.stage03c_inflections import (
    Stage03cOptions,
    build_stage03c,
)

if TYPE_CHECKING:
    from pathlib import Path


def _write_tsv(path: Path, header: str, rows: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join([header, *rows]) + "\n", encoding="utf-8")


def _read_table(path: Path) -> dict[tuple[str, str], list[str]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return {
        (cols[0], cols[1]): cols[2:]
        for cols in (line.split("\t") for line in lines[1:])
    }


def test_stage03c_segments_inflections_and_propagates_cuts(
    tmp_path: Path,
) -> None:
    """Split clean inflections, discover prefixes, propagate cuts."""
    s2 = tmp_path / "02"
    s3a = tmp_path / "03a"
    s3b = tmp_path / "03b"
    out = tmp_path / "03c"

    _write_tsv(
        s2 / "inflections.tsv",
        "word\tbase_lemma\tin_metamorphosis\tin_sgjp\tin_polimorf\t"
        "in_nkjp1m\tsource_count",
        [
            # Clean noun + propagated Stage 03a suffix cut
            "słownika\tsłownik\t0\t1\t1\t0\t2",
            "słownikami\tsłownik\t0\t1\t1\t0\t2",
            # Clean compound + propagated Stage 03b + 03a cuts
            "anarchokapitalizmu\tanarchokapitalizm\t0\t1\t1\t0\t2",
            # Zero-ending form (abaka -> abak) + alternation (matce)
            "abak\tabaka\t0\t1\t1\t0\t2",
            "matki\tmatka\t0\t1\t1\t0\t2",
            "matce\tmatka\t0\t1\t1\t0\t2",
            # Verb ending in -ć + discovered nie- prefix
            "czytam\tczytać\t0\t1\t1\t0\t2",
            "czytający\tczytać\t0\t1\t1\t0\t2",
            "nieczytający\tczytać\t0\t1\t1\t0\t2",
            # Adjective with Stage 03a prefix cut + nie- prefix
            "bezdomnego\tbezdomny\t0\t1\t1\t0\t2",
            "niebezdomnego\tbezdomny\t0\t1\t1\t0\t2",
            # Noun ending in -ć must NOT strip -ć (ć->ci is alternation)
            "sieci\tsieć\t0\t1\t1\t0\t2",
            "sieciach\tsieć\t0\t1\t1\t0\t2",
            # Non-alphabetic ending deferred
            "abs-em\tabs\t0\t1\t1\t0\t2",
            # Short stem (< 2) sent to linguistic/alternations.tsv
            "mnie\tja\t0\t1\t1\t0\t2",
        ],
    )
    _write_tsv(
        s3a / "prefix_segmentations.tsv",
        "word\tmorphs",
        ["bezdomny\tbez+domny"],
    )
    _write_tsv(
        s3a / "suffix_segmentations.tsv",
        "word\tmorphs",
        [
            "słownik\tsłow+nik",
            "anarchokapitalizm\tanarchokapital+izm",
        ],
    )
    _write_tsv(
        s3b / "compounds_o.tsv",
        "word\tbefore\tchain\tafter\tstems",
        ["anarchokapitalizm\t\tanarch+o+kapitalizm\t\t2"],
    )

    result = build_stage03c(
        Stage03cOptions(
            stage02_dir=s2,
            stage03a_dir=s3a,
            stage03b_dir=s3b,
            output_dir=out,
            min_prefix_lemmas=2,
            segmentation_sample_modulus=1,
            propagated_sample_modulus=1,
            alternation_sample_modulus=1,
            non_alpha_sample_modulus=1,
        )
    )

    seg = _read_table(result.segmentations_path)
    prop = _read_table(result.propagated_path)
    alt = _read_table(result.alternations_path)
    non_alpha = _read_table(result.non_alpha_path)

    # Clean inflection segmentations
    assert seg[("słownika", "słownik")] == ["", "słownik", "a", "słownik+a"]
    assert seg[("abak", "abaka")] == ["", "abak", "", "abak"]
    assert seg[("matki", "matka")] == ["", "matk", "i", "matk+i"]
    assert seg[("czytam", "czytać")] == ["", "czyt", "am", "czyt+am"]
    assert seg[("nieczytający", "czytać")] == [
        "nie",
        "czyt",
        "ający",
        "nie+czyt+ający",
    ]
    assert seg[("niebezdomnego", "bezdomny")] == [
        "nie",
        "bezdomn",
        "ego",
        "nie+bezdomn+ego",
    ]

    # Propagated multi-layer segmentations from Stage 03a/03b
    assert prop[("słownikami", "słownik")] == ["słow+nik", "słow+nik+ami"]
    assert prop[("anarchokapitalizmu", "anarchokapitalizm")] == [
        "anarch+o+kapital+izm",
        "anarch+o+kapital+izm+u",
    ]
    assert prop[("niebezdomnego", "bezdomny")] == [
        "bez+domny",
        "nie+bez+domn+ego",
    ]

    # Non-alphabetic ending deferred; alternations in linguistic/
    assert non_alpha == {("abs-em", "abs"): ["", "abs", "-em"]}
    assert alt == {
        ("matce", "matka"): ["matk", "stem_alternation"],
        ("sieci", "sieć"): ["sieć", "stem_alternation"],
        ("sieciach", "sieć"): ["sieć", "stem_alternation"],
        ("mnie", "ja"): ["j", "short_stem"],
    }
    assert result.prefixes == {"nie": 2}
    assert result.zero_ending_rows == 1
    assert result.linguistic == {"short_stem": 1, "stem_alternation": 3}

    summary = yaml.safe_load(result.summary_path.read_text(encoding="utf-8"))
    assert summary["stage"] == "03c_inflections"
    assert summary["discovered_prefixes"] == ["nie"]
    assert summary["stats"]["clean_rows"] == len(seg)
    assert summary["stats"]["propagated_rows"] == len(prop)
