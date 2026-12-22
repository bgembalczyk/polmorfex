"""Cross-stage contract invariants between 00c and 01-04 (AUD-22)."""

from typing import TYPE_CHECKING

from polmorfex.core.paths import (
    PARSED_SOURCES_DIRNAME,
    WORD_RELATIONS_DIRNAME,
    WORDS_DIRNAME,
    WORDS_FILENAME,
)
from polmorfex.pipeline.runner import PipelineOptions, run_pipeline
from tests.test_base_lemmas_and_relations import create_fixture_sources
from tests.test_helpers import (
    assert_morph_and_public_contract,
    assert_relations_contract,
    collect_00c_facts,
    read_tsv,
)

if TYPE_CHECKING:
    from pathlib import Path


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


def test_stage_00c_to_04_invariants(tmp_path: Path) -> None:
    """Verify key semantic invariants preserved from 00c through 04."""
    sources_dir, stages_dir = _build_full_fixture(tmp_path)
    known_sources, nkjp_freq, sgjp_homonyms, manual_words = collect_00c_facts(
        stages_dir / PARSED_SOURCES_DIRNAME
    )

    words_rows = {
        row["word"]: row
        for row in read_tsv(stages_dir / WORDS_DIRNAME / WORDS_FILENAME)
    }
    # Multiple analyses, homonyms, and affix lists preserved from 00c.
    assert {"mama", "mieć"} <= set(words_rows["mamy"]["lemmas"].split("|"))
    assert sgjp_homonyms <= set(words_rows["słowo"]["homonyms"].split("|"))
    assert {"wiktionary_prefixes", "wiktionary_suffixes"} <= known_sources

    # Token frequencies match 00c nkjp1m counts.
    for token in ("dom", "słowa", "że"):
        assert f"nkjp1m={nkjp_freq[token]}" in words_rows[token]["freq"]

    assert_relations_contract(
        stages_dir / WORD_RELATIONS_DIRNAME, known_sources
    )
    assert_morph_and_public_contract(
        sources_dir, stages_dir, known_sources, manual_words
    )
