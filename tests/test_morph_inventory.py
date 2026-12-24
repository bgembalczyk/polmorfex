"""Tests for word decompositions, morph inventories, and runner."""

from typing import TYPE_CHECKING

import pytest

from polmorfex.pipeline import (
    PipelineOptions,
    build_morph_inventory,
    run_pipeline,
)
from polmorfex.pipeline.typed_segments import (
    TypedSegmentRow,
    TypedSegmentsWriter,
    iter_typed_segments,
)
from tests.test_helpers import (
    create_fixture_sources,
    load_yaml_mapping,
    read_by_key,
    setup_fixture_stages,
)

if TYPE_CHECKING:
    from pathlib import Path


def test_morph_inventory_word_decompositions_and_invariants(
    tmp_path: Path,
) -> None:
    """Verify typed word decompositions, origins, and invariants."""
    opts = setup_fixture_stages(tmp_path)
    result = build_morph_inventory(opts)
    words = read_by_key(result.word_morphs_path, key_cols=2)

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
    assert words[("abs-em", "abs")]["analysis_source"] == "03d_inflection"

    assert words[("niebezdomnego", "bezdomny")]["morphs"] == "nie+bez+domn+ego"
    assert (
        words[("niebezdomnego", "bezdomny")]["morph_types"]
        == "prefix+prefix+stem+ending"
    )
    assert (
        words[("niebezdomnego", "bezdomny")]["analysis_source"]
        == "03d_propagated_prefix"
    )
    assert words[("niebezdomnego", "bezdomny")]["pos"] == "J"

    assert words[("domowego", "domowy")]["morphs"] == "dom+ow+ego"
    assert words[("domowego", "domowy")]["morph_types"] == "stem+suffix+ending"
    assert (
        words[("domowego", "domowy")]["analysis_source"]
        == "03d_propagated_suffix"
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
        == "03d_propagated_compound"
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
        == "03d_propagated_prefix_suffix"
    )
    assert (
        words[("bezczynność", "bezczynność")]["analysis_source"]
        == "03b_prefix_suffix"
    )

    assert words[("niebezdomnie", "bezdomny")]["morphs"] == "nie+bez+domn+ie"
    assert (
        words[("niebezdomnie", "bezdomny")]["morph_types"]
        == "prefix+prefix+stem+suffix"
    )
    assert (
        words[("niebezdomnie", "bezdomny")]["analysis_source"]
        == "03d_adverb_propagated"
    )

    assert words[("szybko", "szybki")]["morphs"] == "szybk+o"
    assert words[("szybko", "szybki")]["morph_types"] == "stem+suffix"
    assert words[("szybko", "szybki")]["analysis_source"] == "03d_adverb"
    assert words[("aczkolwiek", "aczkolwiek")]["analysis_source"] == (
        "03d_uninflected"
    )
    assert (
        words[("anarchokapitalizm", "anarchokapitalizm")]["morphs"]
        == "anarch+o+kapital+izm"
    )
    assert (
        words[("anarchokapitalizm", "anarchokapitalizm")]["analysis_source"]
        == "03c_compound"
    )
    assert words[("autostop", "autostop")]["morphs"] == "aut+o+stop"
    assert (
        words[("autostop", "autostop")]["morph_types"] == "stem+interfix+stem"
    )
    assert words[("autostop", "autostop")]["analysis_source"] == "03c_compound"
    assert words[("antybiga", "antybiga")]["analysis_source"] == "03b_prefix"
    assert words[("kociak", "kociak")]["analysis_source"] == "03b_suffix"
    assert words[("abdruk", "abdruk")]["analysis_source"] == "03b_no_cut"


def test_morph_inventory_tables(tmp_path: Path) -> None:
    """Verify per-morph metadata tables, roles, and SUMMARY.yaml."""
    opts = setup_fixture_stages(tmp_path)
    result = build_morph_inventory(opts)

    words = read_by_key(result.word_morphs_path, key_cols=2)
    prefixes = read_by_key(result.prefixes_path)
    suffixes = read_by_key(result.suffixes_path)
    interfixes = read_by_key(result.interfixes_path)
    separators = read_by_key(result.separators_path)
    endings = read_by_key(result.endings_path)
    stems = read_by_key(result.stems_path)
    roles = read_by_key(result.morph_roles_path)

    assert prefixes[("bez",)]["kind"] == "derivational"
    assert prefixes[("bez",)]["deriv_source_pos"] == "J:2,N:1"
    assert prefixes[("bez",)]["is_base_lemma"] == "1"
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
    assert roles[("o",)]["clitic_words"] == "0"

    summary = load_yaml_mapping(
        result.summary_path.read_text(encoding="utf-8")
    )
    assert summary["stage"] == "04_morphs"
    assert summary["pipeline_coverage"]["supported_word_rows"] == len(words)
    assert summary["morph_inventory"]["interfixes"]["morphs"] == ["o"]


def test_morph_inventory_clitics_proper_names_and_nkjp_freq(
    tmp_path: Path,
) -> None:
    """Verify clitics, proper names, tags, and NKJP1M frequencies."""
    opts = setup_fixture_stages(tmp_path)
    result = build_morph_inventory(opts)

    words = read_by_key(result.word_morphs_path, key_cols=2)
    separators = read_by_key(result.separators_path)
    clitics = read_by_key(result.clitics_path)
    endings = read_by_key(result.endings_path)

    assert words[("abs-em", "abs")]["nkjp1m_freq"] == "3"
    assert words[("abs-em", "abs")]["tags"] == "subst:sg:inst:m3"
    assert words[("czytałabym", "czytać")]["morphs"] == "czyt+ała+by+m"
    assert (
        words[("czytałabym", "czytać")]["morph_types"]
        == "stem+ending+clitic+clitic"
    )
    assert words[("czytałabym", "czytać")]["nkjp1m_freq"] == "42"
    assert words[("czytałabym", "czytać")]["tags"] == "cond:sg:f:imperf:pri"

    assert words[("warszawy", "warszawa")]["morphs"] == "warszaw+y"
    assert (
        words[("warszawy", "warszawa")]["analysis_source"]
        == "03d_proper_inflection"
    )
    assert words[("warszawy", "warszawa")]["pos"] == "proper"
    assert words[("warszawy", "warszawa")]["nkjp1m_freq"] == "19"

    assert separators[("-",)]["nkjp1m_freq_sum"] == "3"
    assert clitics[("by",)]["total_words"] == "1"
    assert clitics[("by",)]["gram_classes"] == "cond:1"
    assert clitics[("by",)]["nkjp1m_freq_sum"] == "42"
    assert clitics[("m",)]["unique_endings"] == "1"
    assert endings[("ego",)]["gram_classes"] == "adj:2"
    assert endings[("ego",)]["nkjp1m_freq_sum"] == "14"


def test_run_pipeline_executes_all_steps_end_to_end(tmp_path: Path) -> None:
    """``run_pipeline`` creates all stage summaries cleanly."""
    sources_dir, downloads_dir = create_fixture_sources(tmp_path / "data")
    stages_dir = tmp_path / "stages"

    result = run_pipeline(
        PipelineOptions(
            sources_dir=sources_dir,
            downloads_dir=downloads_dir,
            stages_dir=stages_dir,
            workers=1,
        )
    )

    assert tuple(result.stages) == (
        "00a",
        "00b",
        "00c",
        "01",
        "02",
        "03a",
        "03b",
        "03c",
        "03d",
        "04",
    )
    assert all(
        stage.summary_path.is_file() for stage in result.stages.values()
    )

    assert result.parsed_sources.records > 0
    assert result.morph_inventory.word_rows > 0
    assert result.morph_inventory.summary_path.is_file()


def test_pipeline_selected_sources_and_resume(tmp_path: Path) -> None:
    """Export selected sources and resume the full stage range."""
    sources, downloads = create_fixture_sources(tmp_path / "data")
    stages = tmp_path / "stages"
    selected = frozenset({"morphynet"})
    result = run_pipeline(
        PipelineOptions(
            sources_dir=sources,
            downloads_dir=downloads,
            stages_dir=stages,
            workers=1,
            source_ids=selected,
            to_stage="00",
        )
    )
    assert tuple(result.stages) == ("00a", "00b", "00c")
    for stage in result.stages.values():
        summary = load_yaml_mapping(
            stage.summary_path.read_text(encoding="utf-8")
        )
        assert set(summary["tables"]) == selected
    resumed = run_pipeline(
        PipelineOptions(
            sources_dir=sources,
            downloads_dir=downloads,
            stages_dir=stages,
            workers=1,
            source_ids=selected,
            from_stage="01",
        )
    )
    assert tuple(resumed.stages) == (
        "01",
        "02",
        "03a",
        "03b",
        "03c",
        "03d",
        "04",
    )
    with pytest.raises(ValueError, match="configuration mismatch"):
        run_pipeline(
            PipelineOptions(
                sources_dir=sources,
                downloads_dir=downloads,
                stages_dir=stages,
                workers=1,
                source_ids=frozenset({"sgjp"}),
                from_stage="01",
            )
        )


def test_typed_segments_merge_sorted_streams(tmp_path: Path) -> None:
    """Merge sorted runs using Parquet file metadata."""
    path = tmp_path / "typed_segments.parquet"
    writer = TypedSegmentsWriter(path)
    for word in ("kot", "zamek", "dom"):
        if word == "dom":
            writer.mark_stream_boundary()
        writer.write(
            TypedSegmentRow(
                word=word,
                base_lemma=word,
                analysis_source="03d_inflection",
                is_citation=True,
                proper=False,
                pos="",
                source_mask=0,
                nkjp1m_freq=0,
                tags="",
                zero_ending=False,
                has_infl_prefix=False,
                segments=(),
            )
        )
    writer.close()
    assert [row.word for row in iter_typed_segments(path)] == [
        "dom",
        "kot",
        "zamek",
    ]
