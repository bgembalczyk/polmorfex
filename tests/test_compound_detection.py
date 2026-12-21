"""Tests for Stage 03c word list and filtered compounds."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.compound_detection import (
    Boundaries,
    ChainConfig,
    CompoundDetectionOptions,
    detect_compounds,
    pick_longer,
)

if TYPE_CHECKING:
    from pathlib import Path


def test_detect_compounds_lists_words_of_both_tables(tmp_path: Path) -> None:
    """Words of both tables end up in one sorted list."""
    stage03b = tmp_path / "03b"
    stage03b.mkdir()
    (stage03b / "prefix_segmentations.tsv").write_text(
        "word\tmorphs\npożar\tpo+żar\n", encoding="utf-8"
    )
    (stage03b / "suffix_segmentations.tsv").write_text(
        "word\tmorphs\naaronita\taaron+ita\nabdykować\tabdykow+ać\n",
        encoding="utf-8",
    )
    (stage03b / "no_cut.tsv").write_text(
        "word\nplagiat\nauto\n", encoding="utf-8"
    )
    (stage03b / "deferred").mkdir()
    (stage03b / "deferred" / "several_cuts.tsv").write_text(
        "word\tmorphs\n", encoding="utf-8"
    )
    (stage03b / "stems.tsv").write_text(
        "morph\twords\nauto\t1\nplagiat\t1\nabdykow\t1\n",
        encoding="utf-8",
    )
    (stage03b / "prefixes.tsv").write_text(
        "morph\twords\npo\t1\n", encoding="utf-8"
    )

    result = detect_compounds(
        CompoundDetectionOptions(
            derivations_seg_dir=stage03b,
            word_relations_dir=None,
            output_dir=tmp_path / "out",
        )
    )

    lines = result.words_path.read_text(encoding="utf-8").splitlines()
    assert lines == ["word", "aaronita", "abdykować", "pożar"]
    header = ["word\tbefore\tchain\tafter\tstems\tsources"]
    o_lines = result.compounds_o_path.read_text(encoding="utf-8").splitlines()
    other_lines = result.compounds_other_path.read_text(
        encoding="utf-8"
    ).splitlines()
    assert o_lines == header
    assert other_lines == header
    assert result.compounds == {"o": 0, "other": 0}
    assert result.words["total"] == len(lines) - 1


def test_detect_compounds_filters_false_positives_and_splits_interfixes(
    tmp_path: Path,
) -> None:
    """Filter bad cuts and suffixes at interfixes; split o vs other."""
    stage02 = tmp_path / "02"
    stage02.mkdir()
    (stage02 / "derivations.tsv").write_text(
        "word\tbase_lemma\tmorpheme\taffix_type\tsource_pos\ttarget_pos\t"
        "sources\n"
        "borsukowaty\tborsuk\towaty\tsuffix\tN\tJ\tmorphynet\n"
        "borsukowatość\tborsukowaty\tość\tsuffix\tJ\tN\tmorphynet\n",
        encoding="utf-8",
    )
    (stage02 / "ambiguous.tsv").write_text(
        "word\tbase_lemma\tmorpheme\taffix_type\tsource_pos\ttarget_pos\t"
        "sources\n",
        encoding="utf-8",
    )

    stage03b = tmp_path / "03b"
    stage03b.mkdir()
    (stage03b / "prefix_segmentations.tsv").write_text(
        "word\tmorphs\n"
        "autostrzykawka\tauto+strzykawka\n"
        "centymetr\tcenty+metr\n"
        "długopęd\tdługo+pęd\n"
        "nadużyć\tnad+użyć\n"
        "porobić\tpo+robić\n",
        encoding="utf-8",
    )
    (stage03b / "suffix_segmentations.tsv").write_text(
        "word\tmorphs\n"
        "azotowiec\tazot+owiec\n"
        "bonusik\tbonus+ik\n"
        "borsukowatość\tborsukowat+ość\n"
        "brzuchomówca\tbrzuchomów+ca\n"
        "makroekonomia\tmakroekonom+ia\n"
        "mówca\tmów+ca\n",
        encoding="utf-8",
    )
    (stage03b / "no_cut.tsv").write_text(
        "word\n"
        "akr\nazot\nbić\nbon\nborsuk\nbrzuch\ncent\nekonom\nmetr\n"
        "nad\npęd\npor\nsik\nwat\nwiec\nżyć\n",
        encoding="utf-8",
    )
    (stage03b / "deferred").mkdir()
    (stage03b / "deferred" / "several_cuts.tsv").write_text(
        "word\tmorphs\nstrzykawka\tstrzyk+aw+ka\n", encoding="utf-8"
    )
    (stage03b / "stems.tsv").write_text(
        "morph\twords\n"
        "akr\t1\naut\t1\nazot\t1\nbić\t1\nbon\t1\nborsuk\t1\nbrzuch\t1\n"
        "cent\t1\ndług\t1\nekonom\t1\nmetr\t1\nmówca\t1\nnad\t1\n"
        "pęd\t1\npor\t1\nsik\t1\nstrzykawka\t1\nwat\t1\nwiec\t1\nżyć\t1\n",
        encoding="utf-8",
    )
    (stage03b / "prefixes.tsv").write_text(
        "morph\twords\nauto\t1\ncenty\t1\ndługo\t1\nnad\t1\npo\t1\n",
        encoding="utf-8",
    )

    result = detect_compounds(
        CompoundDetectionOptions(
            derivations_seg_dir=stage03b,
            word_relations_dir=stage02,
            output_dir=tmp_path / "out",
        )
    )

    o_rows = result.compounds_o_path.read_text(encoding="utf-8").splitlines()
    other_rows = result.compounds_other_path.read_text(
        encoding="utf-8"
    ).splitlines()

    assert o_rows == [
        "word\tbefore\tchain\tafter\tstems\tsources",
        "brzuchomówca\t\tbrzuch+o+mówca\t\t2\t",
        "długopęd\t\tdług+o+pęd\t\t2\t",
    ]
    assert result.compounds_other_path.parent.name == "deferred"
    assert other_rows == [
        "word\tbefore\tchain\tafter\tstems\tsources",
        "centymetr\t\tcent+y+metr\t\t2\t",
    ]
    assert result.compounds == {"o": 2, "other": 1}


def test_find_chain_long_multi_part_and_no_interfix() -> None:
    """Long compounds resolve cleanly; absent interfixes return None."""
    stems = frozenset({"auto", "moto", "term", "radio", "metr"})
    cfg = ChainConfig(
        first_stems=stems,
        continue_stems=stems,
        last_stems=stems,
        interfixes=("o",),
        min_stem_length=3,
    )
    word = "autoomotootermoradioometr"
    bounds = Boundaries(
        pref_ends=frozenset({0}),
        suf_starts=frozenset({len(word)}),
        pref_cuts=frozenset(),
        suf_at={},
        direct_cuts=(),
    )
    assert cfg.find_chain(word, bounds, {}) == (
        0,
        len(word),
        ("auto", "o", "moto", "o", "term", "o", "radio", "o", "metr"),
    )
    no_o = "autametr"
    no_o_bounds = Boundaries(
        pref_ends=frozenset({0}),
        suf_starts=frozenset({len(no_o)}),
        pref_cuts=frozenset(),
        suf_at={},
        direct_cuts=(),
    )
    assert cfg.find_chain(no_o, no_o_bounds, {}) is None


def test_pick_longer_first_chain_wins_tie() -> None:
    """The incumbent chain wins when a candidate is no longer."""
    first = (0, 6, ("auto", "o", "metr"))
    same_len = (0, 6, ("radi", "o", "ometr"))
    longer = (0, 8, ("auto", "o", "metr", "o"))
    shorter = (0, 4, ("auto",))
    assert pick_longer(None, first) == first
    assert pick_longer(first, same_len) == first
    assert pick_longer(first, shorter) == first
    assert pick_longer(first, longer) == longer
