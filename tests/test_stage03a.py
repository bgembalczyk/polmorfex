"""Tests for Stage 03a morph segmentation."""

from typing import TYPE_CHECKING

import pytest

from polmorfex.stages.stage03a_segmentation import (
    Reason,
    Stage03aOptions,
    build_stage03a,
    split_inflection,
    split_prefix,
    split_suffix,
)

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    ("word", "base", "suffix", "expected"),
    [
        (
            "abdykowanie",
            "abdykować",
            "anie",
            ("abdykow+anie", "abdykow+ać"),
        ),
        ("aaronita", "aaron", "ita", ("aaron+ita", "aaron+0")),
        ("abadanka", "abadańczyk", "ka", Reason.STEM_MISMATCH),
        ("amerykanka", "ameryka", "an", Reason.AFFIX_NOT_IN_WORD),
    ],
)
def test_split_suffix(
    word: str,
    base: str,
    suffix: str,
    expected: tuple[str, str] | Reason,
) -> None:
    """Suffixed words split only when the stem is unchanged."""
    assert split_suffix(word, base, suffix) == expected


def test_split_prefix() -> None:
    """Prefixed words split only when the base is unchanged."""
    assert split_prefix("przebiec", "biec", "prze") == (
        "prze+biec",
        "biec+0",
    )
    assert split_prefix("dojść", "iść", "do") is Reason.PREFIX_MISMATCH


def test_split_inflection() -> None:
    """Forms split after their longest common prefix."""
    assert split_inflection("aborcyjna", "aborcyjny") == (
        "aborcyjn+a",
        "aborcyjn+y",
    )
    assert split_inflection("domami", "dom") == ("dom+ami", "dom+0")
    assert split_inflection("lata", "rok") is Reason.NO_COMMON_PREFIX


def test_build_stage03a_separates_deferred_pairs(tmp_path: Path) -> None:
    """Alternations go to their own list, not into the splits."""
    stage02 = tmp_path / "stage02"
    stage02.mkdir()
    derivation_header = "word\tbase_lemma\tmorpheme\taffix_type\n"
    (stage02 / "derivations.tsv").write_text(
        derivation_header
        + "aaronita\taaron\tita\tsuffix\n"
        + "abadanka\tabadańczyk\tka\tsuffix\n",
        encoding="utf-8",
    )
    (stage02 / "ambiguous.tsv").write_text(
        derivation_header + "abdykowanie\tabdykować\tanie\tsuffix\n",
        encoding="utf-8",
    )
    (stage02 / "inflections.tsv").write_text(
        "word\tbase_lemma\naaronem\taaron\naaronów\taaron\nlata\trok\n",
        encoding="utf-8",
    )

    result = build_stage03a(
        Stage03aOptions(stage02_dir=stage02, output_dir=tmp_path / "out")
    )

    rows = result.segmentations_path.read_text(encoding="utf-8").splitlines()
    assert rows[1] == (
        "aaronita\taaron+ita\taaron\taaron+0\tderivation\tsuffix"
    )
    assert result.segmented == {
        "derivation": 1,
        "ambiguous": 1,
        "inflection": 2,
    }
    assert result.deferred == {"no_common_prefix": 1, "stem_mismatch": 1}
    alternations = tmp_path / "out" / "deferred" / "alternations.tsv"
    assert "abadanka" in alternations.read_text(encoding="utf-8")
    assert result.lemmas_with_conflicting_splits == 0
