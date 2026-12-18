"""Tests for Stage 01: the merged word list of all sources."""

import zipfile
from collections import Counter, defaultdict
from typing import TYPE_CHECKING

from polmorfex.core.word_readers import Entry
from polmorfex.pipeline.words import (
    Facts,
    WordsOptions,
    _record,
    collect_words,
)
from tests.test_base_lemmas_and_relations import _create_fixture_sources

if TYPE_CHECKING:
    from pathlib import Path

    import pytest


def _table(path: Path) -> dict[str, dict[str, str]]:
    header, *lines = path.read_text(encoding="utf-8").splitlines()
    rows = (
        dict(zip(header.split("\t"), x.split("\t"), strict=True))
        for x in lines
    )
    return {row["word"]: row for row in rows}


def test_words_merge_metadata_and_keep_closed_sources_local(
    tmp_path: Path,
) -> None:
    """One row per word; the sample holds only open-licensed values."""
    sources_dir, downloads_dir = _create_fixture_sources(tmp_path / "data")
    wfn = downloads_dir / "lexical" / "polish_wfn" / "polish-wfn-0.5.zip"
    with zipfile.ZipFile(wfn, "a") as archive:
        member = "polish-wfn-0.5/polish-wfn.tsv"
        rows = archive.read(member).decode() + "3\ttylkowfn\ttylkowfn\t\t\n"
    with zipfile.ZipFile(wfn, "w") as archive:
        archive.writestr(member, rows)
    result = collect_words(
        WordsOptions(
            sources_dir=sources_dir,
            downloads_dir=downloads_dir,
            output_dir=tmp_path / "out",
            sample_modulus=1,
            workers=1,
        )
    )
    full = _table(result.data_path)
    sample = _table(result.sample_path)

    # Forms and lemmas are both words; a lemma says who lists it.
    assert full["słowa"]["lemmas"] == "słowo"
    assert full["słowa"]["lemma_in"] == "-"
    assert "sgjp" in full["słowo"]["lemma_in"]
    # Known only to the non-commercial Polish WFN: local file only.
    assert full["tylkowfn"]["sources"] == "polish_wfn"
    assert "tylkowfn" not in sample
    assert "polish_wfn" in full["dom"]["sources"]
    assert "polish_wfn" not in sample["dom"]["sources"]
    # One POS column: a coarse code never repeats a full tag.
    for row in full.values():
        tags = row["pos"].split("|")
        assert not ("N" in tags and any(t.startswith("subst") for t in tags))


def test_line_breaks_in_a_value_stay_in_one_cell() -> None:
    """A tab or newline inside a source value must not split the row."""
    facts: Facts = defaultdict(set)
    _record(Entry("kot\n", qualifiers="a\tb"), "sgjp", facts, Counter())
    assert ("qualifiers", "a b") in facts["kot"]


def test_flushing_early_does_not_change_the_words(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Workers write out in parts; the merge must join them again."""
    sources_dir, downloads_dir = _create_fixture_sources(tmp_path / "data")

    def run(name: str) -> str:
        result = collect_words(
            WordsOptions(
                sources_dir=sources_dir,
                downloads_dir=downloads_dir,
                output_dir=tmp_path / name,
                workers=1,
            )
        )
        return result.data_path.read_text(encoding="utf-8")

    whole = run("whole")
    monkeypatch.setattr("polmorfex.pipeline.words._FLUSH_WORDS", 1)
    assert run("parts") == whole


def test_invisible_characters_and_glued_punctuation_are_cut() -> None:
    """A soft hyphen or a bracket must not make a second word."""
    facts: Facts = defaultdict(set)
    for form in ("trzy\u00adcyfrowy", "domu)", "nie?", "rosji/\u2026"):
        _record(Entry(form), "sgjp", facts, Counter())
    assert sorted(facts) == ["domu", "nie", "rosji", "trzycyfrowy"]
