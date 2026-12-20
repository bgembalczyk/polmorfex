"""Cross-stage contract invariants between 00c and 01-04 (AUD-22)."""

import csv
from collections import Counter
from typing import TYPE_CHECKING

from polmorfex.core.io import load_yaml
from polmorfex.core.morphology import MORPH_SEPARATOR
from polmorfex.core.paths import (
    MORPH_INVENTORY_DIRNAME,
    PARSED_SOURCES_DIRNAME,
    WORD_RELATIONS_DIRNAME,
    WORDS_DIRNAME,
    WORDS_FILENAME,
)
from polmorfex.core.source_flags import public_source_ids
from polmorfex.pipeline.parsed_sources import parsed_word_inputs
from polmorfex.pipeline.relations import SYMMETRIC
from polmorfex.pipeline.runner import PipelineOptions, run_pipeline
from tests.test_base_lemmas_and_relations import create_fixture_sources

if TYPE_CHECKING:
    from pathlib import Path


def _read_tsv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def _build_full_fixture(tmp_path: Path) -> tuple[Path, Path]:
    sources_dir, downloads_dir = create_fixture_sources(tmp_path / "data")
    stages_dir = tmp_path / "stages"
    run_pipeline(
        PipelineOptions(
            sources_dir=sources_dir,
            downloads_dir=downloads_dir,
            stages_dir=stages_dir,
            from_stage="00a",
            to_stage="04",
            workers=1,
            source_ids=None,
        )
    )
    return sources_dir, stages_dir


def _collect_00c_facts(
    parsed_dir: Path,
) -> tuple[set[str], Counter[str], set[str], set[str]]:
    known_sources: set[str] = set()
    nkjp_freq: Counter[str] = Counter()
    sgjp_homonyms: set[str] = set()
    manual_words: set[str] = set()
    for source_id, reader in parsed_word_inputs(parsed_dir, workers=1):
        known_sources.add(source_id)
        for entry in reader():
            if source_id == "nkjp1m" and entry.form:
                nkjp_freq[entry.form.lower()] += 1
            if source_id == "sgjp" and entry.homonym:
                sgjp_homonyms.add(entry.homonym)
            if source_id == "unisegments_metamorphosis" and entry.segmentation:
                manual_words.add(entry.form.lower())
    return known_sources, nkjp_freq, sgjp_homonyms, manual_words


def _assert_relations_contract(rel_dir: Path, known_sources: set[str]) -> None:
    relations_rows = _read_tsv(rel_dir / "relations.tsv")
    assert relations_rows
    for row in relations_rows:
        assert set(row["sources"].split(",")) <= known_sources
        if row["relation"] in SYMMETRIC:
            assert row["word"] <= row["other"]
    assert _read_tsv(rel_dir / "derivations.tsv")


def _assert_morph_and_public_contract(
    sources_dir: Path,
    stages_dir: Path,
    known_sources: set[str],
    manual_words_00c: set[str],
) -> None:
    morph_dir = stages_dir / MORPH_INVENTORY_DIRNAME
    manual_rows = _read_tsv(morph_dir / "manual_segmentations.tsv")
    assert manual_words_00c <= {row["word"].lower() for row in manual_rows}

    word_morphs = _read_tsv(morph_dir / "word_morphs.tsv")
    assert word_morphs
    for row in word_morphs:
        assert row["morphs"].replace(MORPH_SEPARATOR, "") == row["word"]
    summary_04 = load_yaml(
        (morph_dir / "SUMMARY.yaml").read_text(encoding="utf-8")
    )
    assert summary_04["integrity"].get("surface_differs_from_word") is None

    closed_ids = known_sources - public_source_ids(sources_dir)
    for dirname in (
        WORDS_DIRNAME,
        WORD_RELATIONS_DIRNAME,
        MORPH_INVENTORY_DIRNAME,
    ):
        for sample in (stages_dir / dirname).glob("sample_*.tsv"):
            content = sample.read_text(encoding="utf-8")
            for closed in closed_ids:
                assert closed not in content


def test_stage_00c_to_04_invariants(tmp_path: Path) -> None:
    """Verify key semantic invariants preserved from 00c through 04."""
    sources_dir, stages_dir = _build_full_fixture(tmp_path)
    known_sources, nkjp_freq, sgjp_homonyms, manual_words = _collect_00c_facts(
        stages_dir / PARSED_SOURCES_DIRNAME
    )

    words_rows = {
        row["word"]: row
        for row in _read_tsv(stages_dir / WORDS_DIRNAME / WORDS_FILENAME)
    }
    # Multiple analyses, homonyms, and affix lists preserved from 00c.
    assert {"mama", "mieć"} <= set(words_rows["mamy"]["lemmas"].split("|"))
    assert sgjp_homonyms <= set(words_rows["słowo"]["homonyms"].split("|"))
    assert {"wiktionary_prefixes", "wiktionary_suffixes"} <= known_sources

    # Token frequencies match 00c nkjp1m counts.
    for token in ("dom", "słowa", "że"):
        assert f"nkjp1m={nkjp_freq[token]}" in words_rows[token]["freq"]

    _assert_relations_contract(
        stages_dir / WORD_RELATIONS_DIRNAME, known_sources
    )
    _assert_morph_and_public_contract(
        sources_dir, stages_dir, known_sources, manual_words
    )
