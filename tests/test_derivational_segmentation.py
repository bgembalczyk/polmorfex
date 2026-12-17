"""Tests for Stage 03a morph segmentation."""

from typing import TYPE_CHECKING

import pytest

from polmorfex.core.morphology import (
    SplitReason,
    render_cuts,
    split_prefix,
    split_suffix,
)
from polmorfex.pipeline.derivational_segmentation import (
    DerivationalSegmentationOptions,
    segment_derivations,
)

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    ("word", "base", "suffix", "expected"),
    [
        ("abdykowanie", "abdykować", "anie", (7, 7)),
        ("aaronita", "aaron", "ita", (5, 5)),
        ("abadanka", "abadańczyk", "ka", SplitReason.STEM_MISMATCH),
        ("amerykanka", "ameryka", "an", SplitReason.AFFIX_NOT_IN_WORD),
    ],
)
def test_split_suffix(
    word: str,
    base: str,
    suffix: str,
    expected: tuple[int, int] | SplitReason,
) -> None:
    """Suffixed words split only when the stem is unchanged."""
    assert split_suffix(word, base, suffix) == expected


def test_split_prefix() -> None:
    """Prefixed words split only when the base is unchanged."""
    assert split_prefix("przebiec", "biec", "prze") == (4, 4)
    assert split_prefix("dojść", "iść", "do") is SplitReason.PREFIX_MISMATCH


def test_render_cuts_combines_cuts() -> None:
    """All cuts of a word end up in one split."""
    assert render_cuts("stereotypowy", {9, 11}) == "stereotyp+ow+y"
    assert render_cuts("aaron", {5}) == "aaron"
    assert render_cuts("przebiec", {4, 8}) == "prze+biec"


def test_segment_derivations_separates_deferred_pairs(
    tmp_path: Path,
) -> None:
    """Route direct, prefix+suffix, deferred, and linguistic cuts."""
    stage02 = tmp_path / "stage02"
    stage02.mkdir()
    header = "word\tbase_lemma\tmorpheme\taffix_type\t"
    (stage02 / "derivations.tsv").write_text(
        header
        + "sources\n"
        + "aaronita\taaron\tita\tsuffix\tmorphynet\n"
        + "abadanka\tabadańczyk\tka\tsuffix\tmorphynet\n"
        + "przebiec\tbiec\tprze\tprefix\tmorphynet\n"
        # Group 1: direct suffix + base_end -> direct suffix wins
        + "stereotypowy\tstereotyp\towy\tsuffix\tmorphynet\n"
        + "stereotypowo\tstereotypowy\to\tsuffix\tmorphynet\n"
        # Group 2: direct prefix + suffix -> prefix_suffix table
        + "bezczynność\tczynność\tbez\tprefix\tmorphynet\n"
        + "bezczynność\tbezczynny\tość\tsuffix\tmorphynet\n"
        # Group 3: 2 direct suffixes -> deferred/several_cuts.tsv
        + "barwnik\tbarwa\tnik\tsuffix\tmorphynet\n"
        + "barwnik\tbarwny\tik\tsuffix\tmorphynet\n"
        # Group 4: 0 direct + >=2 base_end -> linguistic/ambiguous_cuts
        + "decha\tdeska\tcha\tsuffix\tmorphynet\n"
        + "deseczka\tdeska\teczka\tsuffix\tmorphynet\n"
        # Group 5: 2 direct prefixes -> linguistic/ambiguous_cuts
        + "podrobić\tdrobić\tpo\tprefix\tmorphynet\n"
        + "podrobić\trobić\tpod\tprefix\tmorphynet\n",
        encoding="utf-8",
    )
    (stage02 / "ambiguous.tsv").write_text(
        header
        + "derivation_sources\n"
        + "abdykowanie\tabdykować\tanie\tsuffix\tmorphynet\n",
        encoding="utf-8",
    )

    result = segment_derivations(
        DerivationalSegmentationOptions(
            word_relations_dir=stage02, output_dir=tmp_path / "out"
        )
    )

    prefixes = result.prefixes_path.read_text(encoding="utf-8")
    assert prefixes.splitlines() == [
        "word\tmorphs",
        "przebiec\tprze+biec",
    ]
    suffixes = result.suffixes_path.read_text(encoding="utf-8")
    assert suffixes.splitlines() == [
        "word\tmorphs",
        "aaronita\taaron+ita",
        "abdykowanie\tabdykow+anie",
        "abdykować\tabdykow+ać",
        "barwa\tbarw+a",
        "barwny\tbarwn+y",
        "bezczynny\tbezczynn+y",
        "decha\tde+cha",
        "deseczka\tdes+eczka",
        "stereotypowo\tstereotypow+o",
        "stereotypowy\tstereotyp+owy",
    ]
    prefix_suffix = result.prefix_suffix_path.read_text(encoding="utf-8")
    assert prefix_suffix.splitlines() == [
        "word\tmorphs",
        "bezczynność\tbez+czynn+ość",
    ]
    uncut = tmp_path / "out" / "no_cut.tsv"
    assert uncut.read_text(encoding="utf-8").splitlines() == [
        "word",
        "aaron",
        "biec",
        "czynność",
        "drobić",
        "robić",
        "stereotyp",
    ]
    several = tmp_path / "out" / "deferred" / "several_cuts.tsv"
    assert several.read_text(encoding="utf-8").splitlines() == [
        "word\tmorphs",
        "barwnik\tbarw+n+ik",
    ]
    ambiguous = tmp_path / "out" / "linguistic" / "ambiguous_cuts.tsv"
    assert ambiguous.read_text(encoding="utf-8").splitlines() == [
        "word\tmorphs\treason",
        "deska\tde+s+ka\tmultiple_base_cuts",
        "podrobić\tpo+d+robić\tmultiple_prefix_cuts",
    ]
    lists = {
        name: (tmp_path / "out" / f"{name}.tsv")
        .read_text(encoding="utf-8")
        .splitlines()[1:]
        for name in ("prefixes", "suffixes", "stems")
    }
    assert lists["prefixes"] == ["bez\t1", "prze\t1"]
    assert "owy\t1" in lists["suffixes"]
    assert "ość\t1" in lists["suffixes"]
    assert "czynn\t1" in lists["stems"]
    interfixes = tmp_path / "out" / "interfixes.tsv"
    assert interfixes.read_text(encoding="utf-8").splitlines() == [
        "interfix",
        "o",
        "i",
        "y",
        "u",
        "0",
    ]
    assert result.segmented == {
        "derivation": 12,
        "ambiguous": 1,
    }
    assert result.linguistic == {"stem_mismatch": 1}
    assert result.ambiguous_cuts == {
        "multiple_base_cuts": 1,
        "multiple_prefix_cuts": 1,
    }
    alternations = tmp_path / "out" / "linguistic" / "alternations.tsv"
    assert "abadanka" in alternations.read_text(encoding="utf-8")
    assert result.prefix_suffix_words == 1
    assert result.words_with_several_cuts == 1
