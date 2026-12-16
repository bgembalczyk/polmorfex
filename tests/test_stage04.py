"""Tests for Stage 04 word decompositions and morph inventories."""

from typing import TYPE_CHECKING

import yaml

from polmorfex.stages.stage04_morphs import (
    Stage04Options,
    build_stage04,
)

if TYPE_CHECKING:
    from pathlib import Path


def _write_tsv(path: Path, header: str, rows: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join([header, *rows]) + "\n", encoding="utf-8")


def _read_by_key(
    path: Path,
    key_cols: int = 1,
) -> dict[tuple[str, ...], dict[str, str]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    header = lines[0].split("\t")
    result: dict[tuple[str, ...], dict[str, str]] = {}
    for line in lines[1:]:
        cols = line.split("\t")
        key = tuple(cols[:key_cols])
        result[key] = dict(zip(header, cols, strict=True))
    return result


def _setup_fixture_stages(tmp_path: Path) -> Stage04Options:
    s1 = tmp_path / "01"
    s2 = tmp_path / "02"
    s3a = tmp_path / "03a"
    s3b = tmp_path / "03b"
    s3c = tmp_path / "03c"
    out = tmp_path / "04"

    _write_tsv(
        s1 / "lemmas.tsv",
        "lemma\tin_morphynet\tin_metamorphosis\tin_sgjp\tin_polimorf\t"
        "in_nkjp1m\tsource_count",
        [
            "abak\t0\t0\t1\t1\t0\t2",
            "abaka\t0\t0\t1\t1\t0\t2",
            "aczkolwiek\t0\t0\t1\t1\t1\t3",
            "anarchokapitalizm\t1\t0\t1\t1\t0\t3",
            "antybiga\t1\t0\t0\t0\t0\t1",
            "bez\t0\t0\t1\t1\t1\t3",
            "bezdomny\t1\t0\t1\t1\t1\t4",
            "bezczynność\t1\t0\t1\t1\t1\t4",
            "domowy\t1\t0\t1\t1\t1\t4",
            "nie\t0\t0\t1\t1\t1\t3",
            "o\t0\t0\t1\t1\t1\t3",
            "słownik\t1\t0\t1\t1\t1\t4",
            "szybki\t0\t0\t1\t1\t1\t3",
            "szybko\t0\t0\t1\t1\t1\t3",
        ],
    )
    _write_tsv(
        s2 / "inflections.tsv",
        "word\tbase_lemma\tin_metamorphosis\tin_sgjp\tin_polimorf\t"
        "in_nkjp1m\tsource_count",
        [
            "abak\tabaka\t0\t1\t1\t0\t2",
            "abs-em\tabs\t0\t1\t1\t1\t3",
            "anarchokapitalizmu\tanarchokapitalizm\t0\t1\t1\t0\t2",
            "bezczynności\tbezczynność\t0\t1\t1\t1\t3",
            "domowego\tdomowy\t0\t1\t1\t1\t3",
            "niebezdomnego\tbezdomny\t0\t1\t1\t1\t3",
            "słownikami\tsłownik\t0\t1\t1\t1\t3",
        ],
    )
    _write_tsv(
        s2 / "identity_forms.tsv",
        "word\tin_metamorphosis\tin_sgjp\tin_polimorf\tin_nkjp1m\t"
        "source_count\tpos",
        [
            "abak\t0\t1\t1\t0\t2\tN",
            "abaka\t0\t1\t1\t0\t2\tN",
            "abs\t0\t1\t1\t1\t3\tN",
            "aczkolwiek\t0\t1\t1\t1\t3\t",
            "anarchokapitalizm\t0\t1\t1\t0\t2\tN",
            "bezczynność\t0\t1\t1\t1\t3\tN",
            "bezdomny\t0\t1\t1\t1\t3\tJ",
            "domowy\t0\t1\t1\t1\t3\tJ",
            "niebezdomnie\t0\t1\t1\t0\t2\tR",
            "słownik\t0\t1\t1\t1\t3\tN",
            "szybko\t0\t1\t1\t1\t3\tR",
        ],
    )
    _write_tsv(
        s2 / "derivations.tsv",
        "word\tbase_lemma\tmorpheme\taffix_type\tsource_pos\t"
        "target_pos\tsources",
        [
            "anarchokapitalizm\tanarchokapital\tizm\tsuffix\tN\tN\tmorphynet",
            "antybiga\tbiga\tanty\tprefix\tN\tN\tmorphynet",
            "bezczynność\tczynność\tbez\tprefix\tN\tN\tmorphynet",
            "bezczynność\tbezczynny\tość\tsuffix\tJ\tN\tmorphynet",
            "bezdomny\tdomny\tbez\tprefix\tJ\tJ\tmorphynet",
            "domowy\tdom\towy\tsuffix\tN\tJ\tmorphynet",
            "słownik\tsłowo\tnik\tsuffix\tN\tN\tmorphynet",
        ],
    )
    _write_tsv(
        s2 / "ambiguous.tsv",
        "word\tbase_lemma\tmorpheme\taffix_type\tsource_pos\t"
        "target_pos\tinflection_sources\tderivation_sources",
        [
            "kociak\tkot\tak\tsuffix\tN\tN\tsgjp\tmorphynet",
        ],
    )
    _write_tsv(
        s3a / "prefix_segmentations.tsv",
        "word\tmorphs",
        [
            "antybiga\tanty+biga",
            "bezdomny\tbez+domny",
        ],
    )
    _write_tsv(
        s3a / "suffix_segmentations.tsv",
        "word\tmorphs",
        [
            "anarchokapitalizm\tanarchokapital+izm",
            "domowy\tdom+owy",
            "kociak\tkoci+ak",
            "słownik\tsłow+nik",
        ],
    )
    _write_tsv(
        s3a / "prefix_suffix_segmentations.tsv",
        "word\tmorphs",
        [
            "bezczynność\tbez+czynn+ość",
        ],
    )
    _write_tsv(
        s3a / "no_cut.tsv",
        "word",
        ["abdruk"],
    )
    _write_tsv(
        s3b / "compounds_o.tsv",
        "word\tbefore\tchain\tafter\tstems",
        [
            "anarchokapitalizm\t\tanarch+o+kapitalizm\t\t2",
            "autostop\t\taut+o+stop\t\t2",
        ],
    )
    _write_tsv(
        s3c / "inflection_segmentations.tsv",
        "word\tbase_lemma\tprefix\tstem\tseparator\tending\tmorphs",
        [
            "abak\tabak\t\tabak\t\t\tabak",
            "abak\tabaka\t\tabak\t\t\tabak",
            "abs-em\tabs\t\tabs\t-\tem\tabs+-+em",
            (
                "anarchokapitalizmu\tanarchokapitalizm\t\t"
                "anarchokapitalizm\t\tu\tanarchokapitalizm+u"
            ),
            "bezczynności\tbezczynność\t\tbezczynnośc\t\ti\tbezczynnośc+i",
            "domowego\tdomowy\t\tdomow\t\tego\tdomow+ego",
            ("niebezdomnego\tbezdomny\tnie\tbezdomn\t\tego\tnie+bezdomn+ego"),
            "słownikami\tsłownik\t\tsłownik\t\tami\tsłownik+ami",
        ],
    )
    _write_tsv(
        s3c / "adverb_segmentations.tsv",
        "word\tbase_adj\tprefix\tstem\tsuffix\tmorphs\tpropagated_morphs",
        [
            (
                "niebezdomnie\tbezdomny\tnie\tbezdomn\tie\t"
                "nie+bezdomn+ie\tnie+bez+domn+ie"
            ),
            "szybko\tszybki\t\tszybk\to\tszybk+o\tszybk+o",
        ],
    )
    _write_tsv(
        s3c / "uninflected_words.tsv",
        "word\tpos",
        ["aczkolwiek\t-"],
    )
    return Stage04Options(
        stage01_dir=s1,
        stage02_dir=s2,
        stage03a_dir=s3a,
        stage03b_dir=s3b,
        stage03c_dir=s3c,
        output_dir=out,
        word_sample_modulus=1,
        stem_sample_modulus=1,
    )


def test_stage04_word_decompositions_and_invariants(
    tmp_path: Path,
) -> None:
    """Verify typed word decompositions, origins, and invariants."""
    opts = _setup_fixture_stages(tmp_path)
    result = build_stage04(opts)
    words = _read_by_key(result.word_morphs_path, key_cols=2)

    for (word, _lemma), row in words.items():
        morphs = row["morphs"].split("+")
        mtypes = row["morph_types"].split("+")
        assert "".join(morphs) == word
        assert len(morphs) == len(mtypes) == int(row["morph_count"])
        assert all(val != "" for val in row.values())

    assert ("abak", "abak") in words
    assert ("abak", "abaka") in words
    assert result.dual_analysis_words == 1
    assert result.unique_words == len({w for w, _ in words})

    assert words[("abs-em", "abs")]["morphs"] == "abs+-+em"
    assert words[("abs-em", "abs")]["morph_types"] == "stem+separator+ending"
    assert words[("abs-em", "abs")]["analysis_source"] == "03c_inflection"

    assert words[("niebezdomnego", "bezdomny")]["morphs"] == "nie+bez+domn+ego"
    assert (
        words[("niebezdomnego", "bezdomny")]["morph_types"]
        == "prefix+prefix+stem+ending"
    )
    assert (
        words[("niebezdomnego", "bezdomny")]["analysis_source"]
        == "03c_propagated_prefix"
    )
    assert words[("niebezdomnego", "bezdomny")]["pos"] == "J"

    assert words[("domowego", "domowy")]["morphs"] == "dom+ow+ego"
    assert words[("domowego", "domowy")]["morph_types"] == "stem+suffix+ending"
    assert (
        words[("domowego", "domowy")]["analysis_source"]
        == "03c_propagated_suffix"
    )

    assert (
        words[("anarchokapitalizmu", "anarchokapitalizm")]["morphs"]
        == "anarch+o+kapital+izm+u"
    )
    assert (
        words[("anarchokapitalizmu", "anarchokapitalizm")]["morph_types"]
        == "stem+interfix+stem+suffix+ending"
    )
    assert (
        words[("anarchokapitalizmu", "anarchokapitalizm")]["analysis_source"]
        == "03c_propagated_compound"
    )

    assert (
        words[("bezczynności", "bezczynność")]["morphs"] == "bez+czynn+ośc+i"
    )
    assert (
        words[("bezczynności", "bezczynność")]["morph_types"]
        == "prefix+stem+suffix+ending"
    )
    assert (
        words[("bezczynności", "bezczynność")]["analysis_source"]
        == "03c_propagated_prefix_suffix"
    )
    assert (
        words[("bezczynność", "bezczynność")]["analysis_source"]
        == "03a_prefix_suffix"
    )

    assert words[("niebezdomnie", "bezdomny")]["morphs"] == "nie+bez+domn+ie"
    assert (
        words[("niebezdomnie", "bezdomny")]["morph_types"]
        == "prefix+prefix+stem+suffix"
    )
    assert (
        words[("niebezdomnie", "bezdomny")]["analysis_source"]
        == "03c_adverb_propagated"
    )

    assert words[("szybko", "szybki")]["morphs"] == "szybk+o"
    assert words[("szybko", "szybki")]["morph_types"] == "stem+suffix"
    assert words[("szybko", "szybki")]["analysis_source"] == "03c_adverb"
    assert words[("aczkolwiek", "aczkolwiek")]["analysis_source"] == (
        "03c_uninflected"
    )
    assert (
        words[("anarchokapitalizm", "anarchokapitalizm")]["morphs"]
        == "anarch+o+kapital+izm"
    )
    assert (
        words[("anarchokapitalizm", "anarchokapitalizm")]["analysis_source"]
        == "03b_compound"
    )
    assert words[("autostop", "autostop")]["morphs"] == "aut+o+stop"
    assert (
        words[("autostop", "autostop")]["morph_types"] == "stem+interfix+stem"
    )
    assert words[("autostop", "autostop")]["analysis_source"] == "03b_compound"
    assert words[("antybiga", "antybiga")]["analysis_source"] == "03a_prefix"
    assert words[("kociak", "kociak")]["analysis_source"] == "03a_suffix"
    assert words[("abdruk", "abdruk")]["analysis_source"] == "03a_no_cut"


def test_stage04_morph_inventory_tables(tmp_path: Path) -> None:
    """Verify per-morph metadata tables, roles, and SUMMARY.yaml."""
    opts = _setup_fixture_stages(tmp_path)
    result = build_stage04(opts)

    words = _read_by_key(result.word_morphs_path, key_cols=2)
    prefixes = _read_by_key(result.prefixes_path)
    suffixes = _read_by_key(result.suffixes_path)
    interfixes = _read_by_key(result.interfixes_path)
    separators = _read_by_key(result.separators_path)
    endings = _read_by_key(result.endings_path)
    stems = _read_by_key(result.stems_path)
    roles = _read_by_key(result.morph_roles_path)

    assert prefixes[("bez",)]["kind"] == "derivational"
    assert prefixes[("bez",)]["deriv_source_pos"] == "J:2,N:1"
    assert prefixes[("bez",)]["is_stage01_lemma"] == "1"
    assert prefixes[("nie",)]["kind"] == "inflectional"
    assert prefixes[("nie",)]["infl_words"] == "2"

    assert suffixes[("ow",)]["kind"] == "derivational_clipped"
    assert suffixes[("ow",)]["canonical_forms"] == "owy"
    assert suffixes[("ow",)]["deriv_source_pos"] == "N:1"
    assert suffixes[("ow",)]["deriv_target_pos"] == "J:1"
    assert suffixes[("o",)]["kind"] == "adverbial"
    assert suffixes[("o",)]["other_roles"] == "interfix"

    assert interfixes[("o",)]["compound_lemmas"] == "2"
    assert interfixes[("o",)]["unique_left_stems"] == "2"
    assert interfixes[("o",)]["other_roles"] == "suffix"

    assert separators[("-",)]["total_words"] == "1"
    assert separators[("-",)]["unique_stems"] == "1"
    assert separators[("-",)]["unique_endings"] == "1"

    assert endings[("0",)]["total_words"] == "2"
    assert endings[("0",)]["citation_words"] == "1"
    assert endings[("0",)]["inflected_words"] == "1"
    assert endings[("ego",)]["prefixed_words"] == "1"

    assert stems[("anarch",)]["compound_left_words"] == "2"
    assert stems[("kapital",)]["compound_right_words"] == "2"
    assert stems[("domn",)]["unique_prefixes"] == "2"
    assert stems[("domn",)]["unique_suffixes"] == "1"
    assert stems[("domn",)]["unique_endings"] == "1"

    assert roles[("o",)]["roles"] == "interfix,suffix"
    assert roles[("o",)]["interfix_words"] == "3"
    assert roles[("o",)]["suffix_words"] == "1"

    summary = yaml.safe_load(result.summary_path.read_text(encoding="utf-8"))
    assert summary["stage"] == "04_morphs"
    assert summary["pipeline_coverage"]["supported_word_rows"] == len(words)
    assert summary["morph_inventory"]["interfixes"]["morphs"] == ["o"]
