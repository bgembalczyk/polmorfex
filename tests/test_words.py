"""Tests for Stage 01: the merged word list of all sources."""

import zipfile
from collections import Counter, defaultdict
from contextlib import ExitStack
from typing import TYPE_CHECKING

import pytest

from polmorfex.core.filters import WORD_LIST_FILTERS
from polmorfex.core.io import SampledTsvWriter
from polmorfex.pipeline.words import WordsOptions, collect_words
from polmorfex.pipeline.words.functions import record
from polmorfex.readers.base.entry import Analysis, Entry
from tests.test_base_lemmas_and_relations import create_fixture_sources
from tests.test_helpers import stage_fixture

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.pipeline.types import Facts


def table(path: Path) -> dict[str, dict[str, str]]:
    """Read a words table as rows keyed by word."""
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
    sources_dir, downloads_dir = create_fixture_sources(tmp_path / "data")
    wfn = downloads_dir / "lexical" / "polish_wfn" / "polish-wfn-0.5.zip"
    with zipfile.ZipFile(wfn, "a") as archive:
        member = "polish-wfn-0.5/polish-wfn.tsv"
        rows = archive.read(member).decode() + "3\ttylkowfn\ttylkowfn\t\t\n"
    with zipfile.ZipFile(wfn, "w") as archive:
        archive.writestr(member, rows)
    result = collect_words(
        WordsOptions(
            parsed_sources_dir=stage_fixture(
                sources_dir, downloads_dir, tmp_path
            ),
            sources_dir=sources_dir,
            downloads_dir=downloads_dir,
            output_dir=tmp_path / "out",
            sample_modulus=1,
            workers=1,
        )
    )
    full = table(result.data_path)
    sample = table(result.sample_path)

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
    record(Entry("kot\n", qualifiers="a\tb"), "sgjp", facts, Counter())
    assert ("qualifiers", "a b") in facts["kot"]


def test_analyses_add_lemmas_tags_and_homonyms_in_clean_cells() -> None:
    """Each analysis of a token counts; a tab stays out of a cell."""
    facts: Facts = defaultdict(set)
    entry = Entry(
        "pachnące",
        "pachnieć",
        "pact",
        token=True,
        analyses=(
            Analysis("pachnieć", pos="pact", tag="\tpact:sg"),
            Analysis("pachnąć", homonym="2", pos="pact", tag="pact:pl"),
        ),
    )
    record(entry, "ccpl", facts, Counter())
    found = facts["pachnące"]
    assert ("lemmas", "pachnąć") in found
    assert {value for column, value in found if column == "pos"} >= {
        "pact:sg",
        "pact:pl",
    }
    assert ("homonyms", "2") in facts["pachnąć"]
    assert not any("\t" in value for _, value in found)


def test_flushing_early_does_not_change_the_words(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Workers write out in parts; the merge must join them again."""
    sources_dir, downloads_dir = create_fixture_sources(tmp_path / "data")

    def run(name: str) -> str:
        result = collect_words(
            WordsOptions(
                parsed_sources_dir=stage_fixture(
                    sources_dir, downloads_dir, tmp_path
                ),
                sources_dir=sources_dir,
                downloads_dir=downloads_dir,
                output_dir=tmp_path / name,
                workers=1,
            )
        )
        return result.data_path.read_text(encoding="utf-8")

    whole = run("whole")
    monkeypatch.setattr("polmorfex.pipeline.words.functions.FLUSH_WORDS", 1)
    assert run("parts") == whole


def test_invisible_characters_and_glued_punctuation_are_cut() -> None:
    """A soft hyphen or a bracket must not make a second word."""
    facts: Facts = defaultdict(set)
    for form in ("trzy\u00adcyfrowy", "domu)", "nie?", "rosji/\u2026"):
        record(Entry(form), "sgjp", facts, Counter())
    assert sorted(facts) == ["domu", "nie", "rosji", "trzycyfrowy"]


@pytest.mark.parametrize(
    ("word", "rules"),
    [
        ("a@b.pl", ["url_or_email"]),
        ("@user", ["starts_with_punctuation", "url_or_email"]),
        ("www.x.org", ["url_or_email"]),
        ("tl-wn322g", ["code_or_id"]),
        ("top10", ["code_or_id"]),
        ("200m", ["number_with_unit"]),
        ("1700z\u0142", ["number_with_unit"]),
        ("xxiv", ["roman_numeral"]),
        ("krwio-", ["combining_form"]),
        ("na pewno", ["multiword"]),
        ("10-latek", []),
        ("5ty", []),
        ("p0lski", []),
        ("j3b4ny", []),
        ("xd", []),
        ("bia\u0142o-czerwony", []),
    ],
)
def test_word_list_filters(word: str, rules: list[str]) -> None:
    """Junk goes; numbers with endings and leetspeak stay."""
    assert [r.name for r in WORD_LIST_FILTERS if r.matches(word)] == rules


def test_e_mail_addresses_never_reach_a_sample(tmp_path: Path) -> None:
    """Every stage samples through the same writer."""
    paths = (tmp_path / "full.tsv", tmp_path / "sample.tsv")
    with ExitStack() as stack:
        table = SampledTsvWriter(stack, paths, ("word",), public_sources=0)
        for word in ("kot", "a@b.pl"):
            table.write_public((word,), [word], sampled=True)
    assert paths[0].read_text().splitlines()[1:] == ["kot", "a@b.pl"]
    assert paths[1].read_text().splitlines()[1:] == ["kot"]


def test_lemma_index_roundtrip_and_fallback(tmp_path: Path) -> None:
    """Lemma index matches words.tsv fallback and preserves homonyms."""
    from polmorfex.core.io import (  # noqa: PLC0415
        load_lemma_masks,
        read_lemma_homonyms,
        write_lemma_index,
    )
    from polmorfex.core.paths import (  # noqa: PLC0415
        LEMMA_INDEX_FILENAME,
        WORDS_FILENAME,
    )
    from polmorfex.core.source_flags import SourceFlag  # noqa: PLC0415

    words_path = tmp_path / WORDS_FILENAME
    words_path.write_text(
        "word\tsources\tlemma_in\thomonyms\n"
        "zamek\tsgjp\tsgjp\t1|2\n"
        "zamku\tsgjp\t-\t-\n",
        encoding="utf-8",
    )
    fallback = load_lemma_masks(words_path)
    assert fallback == {"zamek": int(SourceFlag.SGJP)}

    index_path = tmp_path / LEMMA_INDEX_FILENAME
    count = write_lemma_index(
        index_path, [("zamek", int(SourceFlag.SGJP), "1|2")]
    )
    assert count == 1
    assert load_lemma_masks(words_path) == fallback
    assert read_lemma_homonyms(index_path) == {"zamek": ("1", "2")}
