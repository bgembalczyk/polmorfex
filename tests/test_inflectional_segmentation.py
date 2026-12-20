"""Tests for Stage 03d inflectional segmentation and propagation."""

from typing import TYPE_CHECKING

from polmorfex.core.constants import SAMPLE_MODULUS
from polmorfex.core.io import load_yaml
from polmorfex.pipeline.inflectional_segmentation import (
    InflectionalSegmentationOptions,
    segment_inflections,
)
from tests.test_helpers import write_tsv

if TYPE_CHECKING:
    from pathlib import Path


def write_test_tsv(path: Path, header: str, rows: list[str]) -> None:
    """Write a TSV with a tab-separated ``header``."""
    write_tsv(path, header.split("\t"), rows)


def read_table(path: Path) -> dict[tuple[str, str], list[str]]:
    """Read a table keyed by its first two columns."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return {
        (cols[0], cols[1]): cols[2:]
        for cols in (line.split("\t") for line in lines[1:])
    }


def read_single_table(path: Path) -> dict[str, list[str]]:
    """Read a table keyed by its first column."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return {
        cols[0]: cols[1:] for cols in (line.split("\t") for line in lines[1:])
    }


# Expected default thresholds of ``InflectionalSegmentationOptions``,
# pinned after REF-32 moved the ``DEFAULT_*`` constants to
# ``inflectional_segmentation/constants.py``; every sample modulus is
# the one of all the stages.
EXPECTED_DEFAULT_OPTIONS = {
    "min_prefix_lemmas": 3,
    "min_clitic_lemmas": 3,
    "min_stem_length": 2,
    "min_adverb_stem_length": 3,
    "segmentation_sample_modulus": SAMPLE_MODULUS,
    "proper_sample_modulus": SAMPLE_MODULUS,
    "propagated_sample_modulus": SAMPLE_MODULUS,
    "adverb_sample_modulus": SAMPLE_MODULUS,
    "uninflected_sample_modulus": SAMPLE_MODULUS,
    "alternation_sample_modulus": SAMPLE_MODULUS,
    "non_alpha_sample_modulus": SAMPLE_MODULUS,
}


def test_options_defaults_unchanged() -> None:
    """``InflectionalSegmentationOptions`` keeps its default values."""
    opts = InflectionalSegmentationOptions()
    actual = {
        "min_prefix_lemmas": opts.min_prefix_lemmas,
        "min_clitic_lemmas": opts.min_clitic_lemmas,
        "min_stem_length": opts.min_stem_length,
        "min_adverb_stem_length": opts.min_adverb_stem_length,
        "segmentation_sample_modulus": opts.segmentation_sample_modulus,
        "proper_sample_modulus": opts.proper_sample_modulus,
        "propagated_sample_modulus": opts.propagated_sample_modulus,
        "adverb_sample_modulus": opts.adverb_sample_modulus,
        "uninflected_sample_modulus": opts.uninflected_sample_modulus,
        "alternation_sample_modulus": opts.alternation_sample_modulus,
        "non_alpha_sample_modulus": opts.non_alpha_sample_modulus,
    }
    assert actual == EXPECTED_DEFAULT_OPTIONS


def test_stage03d_segments_inflections_and_propagates_cuts(
    tmp_path: Path,
) -> None:
    """Split clean inflections, discover prefixes, propagate cuts."""
    s2 = tmp_path / "02"
    s3a = tmp_path / "03b"
    s3b = tmp_path / "03c"
    out = tmp_path / "03d"

    write_test_tsv(
        s2 / "inflections.tsv",
        "word\tbase_lemma\tin_metamorphosis\tin_sgjp\tin_polimorf\t"
        "in_nkjp1m\tsource_count",
        [
            # Clean noun + propagated Stage 03b suffix cut
            "słownika\tsłownik\t0\t1\t1\t0\t2",
            "słownikami\tsłownik\t0\t1\t1\t0\t2",
            # Clean compound + propagated Stage 03c + 03b cuts
            "anarchokapitalizmu\tanarchokapitalizm\t0\t1\t1\t0\t2",
            # Zero-ending form (abaka -> abak) + alternation (matce)
            "abak\tabaka\t0\t1\t1\t0\t2",
            "matki\tmatka\t0\t1\t1\t0\t2",
            "matce\tmatka\t0\t1\t1\t0\t2",
            # Verb ending in -ć + discovered nie- prefix
            "czytam\tczytać\t0\t1\t1\t0\t2",
            "czytający\tczytać\t0\t1\t1\t0\t2",
            "nieczytający\tczytać\t0\t1\t1\t0\t2",
            # Adjective with Stage 03b prefix cut + nie- prefix
            "bezdomnego\tbezdomny\t0\t1\t1\t0\t2",
            "niebezdomnego\tbezdomny\t0\t1\t1\t0\t2",
            # Noun ending in -ć must NOT strip -ć (ć->ci is alternation)
            "sieci\tsieć\t0\t1\t1\t0\t2",
            "sieciach\tsieć\t0\t1\t1\t0\t2",
            # Remaining non-alphabetic ending deferred
            "dwu-\tdwa\t0\t1\t1\t0\t2",
            # Short stem (< 2) sent to linguistic/alternations.tsv
            "mnie\tja\t0\t1\t1\t0\t2",
            # Adjective paradigm for deadjectival adverb test
            "abiogennego\tabiogenny\t0\t1\t1\t0\t2",
            "bocianowego\tbocianowy\t0\t1\t1\t0\t2",
        ],
    )
    write_test_tsv(
        s2 / "identity_forms.tsv",
        "word\tin_metamorphosis\tin_sgjp\tin_polimorf\tin_nkjp1m\t"
        "source_count\tpos",
        [
            "abaka\t0\t1\t1\t0\t2\tN",
            "czytać\t0\t1\t1\t0\t2\tV",
            "słownik\t0\t1\t1\t0\t2\tN",
            "bezdomny\t0\t1\t1\t0\t2\tJ",
            "abiogenny\t0\t1\t1\t0\t2\tJ",
            "bocianowy\t0\t1\t1\t0\t2\tJ",
            # Uninflected deadjectival adverbs (direct + nie- prefixed)
            "abiogennie\t0\t1\t1\t0\t2\tR",
            "niebezdomnie\t0\t1\t1\t0\t2\tR",
            # Proper-name town matching stem+o must NOT match as adv
            "bocianowo\t0\t1\t1\t0\t2\tproper",
            # True uninflected function word
            "aczkolwiek\t0\t1\t1\t0\t2\t",
        ],
    )
    write_test_tsv(
        s3a / "prefix_segmentations.tsv",
        "word\tmorphs",
        ["bezdomny\tbez+domny"],
    )
    write_test_tsv(
        s3a / "suffix_segmentations.tsv",
        "word\tmorphs",
        [
            "słownik\tsłow+nik",
            "anarchokapitalizm\tanarchokapital+izm",
        ],
    )
    write_test_tsv(
        s3b / "compounds_o.tsv",
        "word\tbefore\tchain\tafter\tstems",
        ["anarchokapitalizm\t\tanarch+o+kapitalizm\t\t2"],
    )

    result = segment_inflections(
        InflectionalSegmentationOptions(
            word_relations_dir=s2,
            derivations_seg_dir=s3a,
            compounds_dir=s3b,
            output_dir=out,
            min_prefix_lemmas=2,
            segmentation_sample_modulus=1,
            propagated_sample_modulus=1,
            adverb_sample_modulus=1,
            uninflected_sample_modulus=1,
            alternation_sample_modulus=1,
            non_alpha_sample_modulus=1,
        )
    )

    seg = read_table(result.segmentations_path)
    prop = read_table(result.propagated_path)
    adv = read_single_table(result.adverbs_path)
    uninfl = read_single_table(result.uninflected_path)
    alt = read_table(result.alternations_path)
    non_alpha = read_table(result.non_alpha_path)

    # Clean inflection & citation segmentations
    assert seg[("słownika", "słownik")] == [
        "",
        "słownik",
        "",
        "a",
        "",
        "słownik+a",
    ]
    assert seg[("abak", "abaka")] == ["", "abak", "", "", "", "abak"]
    assert seg[("abaka", "abaka")] == ["", "abak", "", "a", "", "abak+a"]
    assert seg[("czytać", "czytać")] == ["", "czyt", "", "ać", "", "czyt+ać"]
    assert seg[("bezdomny", "bezdomny")] == [
        "",
        "bezdomn",
        "",
        "y",
        "",
        "bezdomn+y",
    ]
    assert seg[("matki", "matka")] == ["", "matk", "", "i", "", "matk+i"]
    assert seg[("czytam", "czytać")] == ["", "czyt", "", "am", "", "czyt+am"]
    assert seg[("nieczytający", "czytać")] == [
        "nie",
        "czyt",
        "",
        "ający",
        "",
        "nie+czyt+ający",
    ]
    assert seg[("niebezdomnego", "bezdomny")] == [
        "nie",
        "bezdomn",
        "",
        "ego",
        "",
        "nie+bezdomn+ego",
    ]

    # Propagated multi-layer segmentations from Stage 03b/03c
    assert prop[("słownikami", "słownik")] == ["słow+nik", "słow+nik+ami"]
    assert prop[("anarchokapitalizmu", "anarchokapitalizm")] == [
        "anarch+o+kapital+izm",
        "anarch+o+kapital+izm+u",
    ]
    assert prop[("niebezdomnego", "bezdomny")] == [
        "bez+domny",
        "nie+bez+domn+ego",
    ]
    assert prop[("bezdomny", "bezdomny")] == ["bez+domny", "bez+domn+y"]

    # Deadjectival adverbs & uninflected words (proper names excluded)
    assert adv == {
        "abiogennie": [
            "abiogenny",
            "",
            "abiogenn",
            "ie",
            "abiogenn+ie",
            "abiogenn+ie",
        ],
        "niebezdomnie": [
            "bezdomny",
            "nie",
            "bezdomn",
            "ie",
            "nie+bezdomn+ie",
            "nie+bez+domn+ie",
        ],
    }
    assert uninfl == {"aczkolwiek": ["-"]}
    assert "bocianowo" not in adv
    assert "bocianowo" not in uninfl

    # Remaining non-alpha deferred; alternations in linguistic/
    assert non_alpha == {("dwu-", "dwa"): ["", "dw", "u-"]}
    assert alt == {
        ("matce", "matka"): ["matk", "stem_alternation"],
        ("sieci", "sieć"): ["sieć", "stem_alternation"],
        ("sieciach", "sieć"): ["sieć", "stem_alternation"],
        ("mnie", "ja"): ["j", "short_stem"],
    }
    assert result.citation_rows == len(
        {"abaka", "czytać", "słownik", "bezdomny", "abiogenny", "bocianowy"}
    )
    assert result.adverb_rows == len(adv)
    assert result.uninflected_rows == len(uninfl)
    assert result.prefixes == {"nie": 2}
    assert result.zero_ending_rows == len({"abak", "słownik"})
    assert result.linguistic == {"short_stem": 1, "stem_alternation": 3}

    summary = load_yaml(result.summary_path.read_text(encoding="utf-8"))
    assert summary["stage"] == "03d_inflections"
    assert summary["discovered_prefixes"] == ["nie"]
    assert summary["stats"]["clean_rows"] == len(seg)
    assert summary["stats"]["propagated_rows"] == len(prop)
    assert summary["stats"]["adverb_rows"] == len(adv)
    assert summary["stats"]["uninflected_rows"] == len(uninfl)


def test_stage03d_handles_separators_and_removes_urls(
    tmp_path: Path,
) -> None:
    """Segment hyphen/apostrophe endings and move URLs to removed/."""
    s2 = tmp_path / "02"
    s3a = tmp_path / "03b"
    s3b = tmp_path / "03c"
    out = tmp_path / "03d"
    apos = "\u2019"

    write_test_tsv(
        s2 / "inflections.tsv",
        "word\tbase_lemma\tin_metamorphosis\tin_sgjp\tin_polimorf\t"
        "in_nkjp1m\tsource_count",
        [
            "abs-em\tabs\t0\t1\t1\t0\t2",
            f"allemande{apos}a\tallemande\t0\t1\t1\t0\t2",
            "dj'ami\tdj\t0\t1\t1\t0\t2",
            "fam-ach\tfama\t0\t1\t1\t0\t2",
            "http://example.org\thttp\t0\t1\t1\t0\t2",
            "news:pl.test\tnews\t0\t1\t1\t0\t2",
            "dwu-\tdwa\t0\t1\t1\t0\t2",
        ],
    )

    result = segment_inflections(
        InflectionalSegmentationOptions(
            word_relations_dir=s2,
            derivations_seg_dir=s3a,
            compounds_dir=s3b,
            output_dir=out,
            segmentation_sample_modulus=1,
            non_alpha_sample_modulus=1,
        )
    )

    seg = read_table(result.segmentations_path)
    assert seg[("abs-em", "abs")] == ["", "abs", "-", "em", "", "abs+-+em"]
    assert seg[(f"allemande{apos}a", "allemande")] == [
        "",
        "allemande",
        apos,
        "a",
        "",
        f"allemande+{apos}+a",
    ]
    assert seg[("dj'ami", "dj")] == ["", "dj", "'", "ami", "", "dj+'+ami"]
    assert seg[("fam-ach", "fama")] == ["", "fam", "-", "ach", "", "fam+-+ach"]

    assert read_table(result.non_alpha_path) == {
        ("dwu-", "dwa"): ["", "dw", "u-"]
    }
    removed_urls = read_single_table(result.removed_urls_path)
    assert removed_urls == {
        "http://example.org": ["http", "polimorf,sgjp"],
        "news:pl.test": ["news", "polimorf,sgjp"],
    }
    assert result.separated_rows == len(seg)
    assert result.separators == {"'": 1, "-": 2, apos: 1}
    assert result.removed_url_rows == len(removed_urls)


def test_stage03d_peels_verb_clitics_and_segments_proper_names(
    tmp_path: Path,
) -> None:
    """Discover verb clitics and segment active proper names."""
    s2 = tmp_path / "02"
    s3a = tmp_path / "03b"
    s3b = tmp_path / "03c"
    out = tmp_path / "03d"

    write_test_tsv(
        s2 / "inflections.tsv",
        "word\tbase_lemma\tin_metamorphosis\tin_sgjp\tin_polimorf\t"
        "in_nkjp1m\tsource_count\tnkjp1m_freq\ttags",
        [
            "czytał\tczytać\t0\t1\t1\t0\t2\t0\tpraet:sg:m1:imperf",
            "czytałem\tczytać\t0\t1\t1\t1\t3\t5\tpraet:sg:m1:imperf:pri",
            "czytała\tczytać\t0\t1\t1\t0\t2\t0\tpraet:sg:f:imperf",
            "czytałaby\tczytać\t0\t1\t1\t0\t2\t0\tcond:sg:f:imperf",
            "czytałabym\tczytać\t0\t1\t1\t1\t3\t2\tcond:sg:f:imperf:pri",
            "czytali\tczytać\t0\t1\t1\t0\t2\t0\tpraet:pl:m1:imperf",
            "czytaliśmy\tczytać\t0\t1\t1\t0\t2\t0\tpraet:pl:m1:imperf:pri",
            "wyczytała\twyczytać\t0\t1\t1\t0\t2\t0\tpraet:sg:f:perf",
            "wyczytałaby\twyczytać\t0\t1\t1\t0\t2\t0\tcond:sg:f:perf",
            "wyczytałabym\twyczytać\t0\t1\t1\t0\t2\t0\tcond:sg:f:perf:pri",
            # Missing feminine base must NOT discover aby/am
            "biegał\tbiegać\t0\t1\t1\t0\t2\t0\tpraet:sg:m1.m2.m3:imperf",
            "biegałaby\tbiegać\t0\t1\t1\t0\t2\t0\tcond:sg:f:imperf",
            "biegałam\tbiegać\t0\t1\t1\t0\t2\t0\tpraet:sg:f:imperf:pri",
            "dobrym\tdobry\t0\t1\t1\t1\t3\t10\tadj:sg:inst:m1:pos",
        ],
    )
    write_test_tsv(
        s2 / "proper_name_inflections.tsv",
        "word\tbase_lemma\tin_metamorphosis\tin_sgjp\tin_polimorf\t"
        "in_nkjp1m\tsource_count\tnkjp1m_freq\ttags",
        [
            "warszawy\twarszawa\t0\t1\t1\t1\t3\t20\tsubst:sg:gen:f",
            "krakowa\tkraków\t0\t1\t1\t1\t3\t15\tsubst:sg:gen:m3",
        ],
    )
    write_test_tsv(
        s2 / "identity_forms.tsv",
        "word\tin_metamorphosis\tin_sgjp\tin_polimorf\tin_nkjp1m\t"
        "source_count\tpos\tnkjp1m_freq\ttags",
        [
            "warszawa\t0\t1\t1\t1\t3\tproper\t30\tsubst:sg:nom:f",
        ],
    )
    write_test_tsv(
        s3a / "prefix_segmentations.tsv",
        "word\tmorphs",
        ["wyczytać\twy+czytać"],
    )

    result = segment_inflections(
        InflectionalSegmentationOptions(
            word_relations_dir=s2,
            derivations_seg_dir=s3a,
            compounds_dir=s3b,
            output_dir=out,
            min_prefix_lemmas=2,
            min_clitic_lemmas=1,
            segmentation_sample_modulus=1,
            proper_sample_modulus=1,
            propagated_sample_modulus=1,
            alternation_sample_modulus=1,
        )
    )

    seg = read_table(result.segmentations_path)
    prop = read_table(result.propagated_path)
    proper = read_table(result.proper_segmentations_path)
    alt = read_table(result.alternations_path)

    assert seg[("czytałabym", "czytać")] == [
        "",
        "czyt",
        "",
        "ała",
        "by+m",
        "czyt+ała+by+m",
    ]
    assert seg[("czytałem", "czytać")] == [
        "",
        "czyt",
        "",
        "ał",
        "em",
        "czyt+ał+em",
    ]
    assert seg[("czytaliśmy", "czytać")] == [
        "",
        "czyt",
        "",
        "ali",
        "śmy",
        "czyt+ali+śmy",
    ]
    assert seg[("biegałaby", "biegać")] == [
        "",
        "bieg",
        "",
        "ała",
        "by",
        "bieg+ała+by",
    ]
    assert seg[("biegałam", "biegać")] == [
        "",
        "bieg",
        "",
        "ała",
        "m",
        "bieg+ała+m",
    ]
    assert seg[("dobrym", "dobry")] == ["", "dobr", "", "ym", "", "dobr+ym"]
    assert prop[("wyczytałabym", "wyczytać")] == [
        "wy+czytać",
        "wy+czyt+ała+by+m",
    ]

    assert proper == {
        ("warszawa", "warszawa"): ["", "warszaw", "", "a", "", "warszaw+a"],
        ("warszawy", "warszawa"): ["", "warszaw", "", "y", "", "warszaw+y"],
    }
    assert ("krakowa", "kraków") in alt
    assert result.proper_clean_rows == len(proper)
    assert result.clitics == {"by": 5, "em": 1, "m": 3, "śmy": 1}
