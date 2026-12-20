"""Byte-level regression test for Stage 01 and Stage 02 artifacts."""

import gzip
import hashlib
import json
from pathlib import Path

import pytest
import yaml

from polmorfex.pipeline import (
    BaseLemmasOptions,
    CompoundDetectionOptions,
    DerivationalSegmentationOptions,
    InflectionalSegmentationOptions,
    MorphInventoryOptions,
    ParsedSourcesOptions,
    RawSourcesOptions,
    WordRelationsOptions,
    build_morph_inventory,
    build_word_relations,
    collect_base_lemmas,
    detect_compounds,
    export_raw_sources,
    parse_sources,
    segment_derivations,
    segment_inflections,
)
from polmorfex.pipeline.source_words import (
    SourceWordsOptions,
    export_source_words,
)
from polmorfex.pipeline.words import WordsOptions, collect_words
from polmorfex.readers.base import files as reader_files
from tests.test_base_lemmas_and_relations import create_fixture_sources

GOLDEN = Path(__file__).with_name("golden.json")


def digest(path: Path) -> str:
    """Return the SHA-256 of ``path``, ignoring absolute paths."""
    data = path.read_bytes()
    if path.name == "SUMMARY.yaml":
        summary = yaml.safe_load(data)
        # The only absolute path in any artifact.
        summary.get("upstream_stage", {}).pop("file", None)
        data = json.dumps(summary, ensure_ascii=False).encode()
    return hashlib.sha256(data).hexdigest()


def set_compression(downloads_dir: Path, *, compressed: bool) -> None:
    """Compress or decompress the downloads in place."""
    for path in sorted(downloads_dir.rglob("*")):
        if not path.is_file() or path.suffix == ".zip":
            continue
        if (path.suffix == ".gz") == compressed:
            continue
        if compressed:
            target = path.with_name(f"{path.name}.gz")
            target.write_bytes(gzip.compress(path.read_bytes()))
        else:
            path.with_suffix("").write_bytes(
                gzip.decompress(path.read_bytes())
            )
        path.unlink()


@pytest.mark.parametrize(
    ("workers", "compressed"),
    [(1, None), (8, False), (8, True)],
)
def test_stage_outputs_match_golden_hashes(
    workers: int,
    compressed: bool | None,  # noqa: FBT001
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Outputs do not depend on workers, chunking or compression."""
    # Force several byte ranges even for tiny fixtures.
    monkeypatch.setattr(reader_files, "MIN_PARALLEL_BYTES", 0)
    sources_dir, downloads_dir = create_fixture_sources(tmp_path / "data")
    # Every fixture source, also those that are disabled by default.
    declared = frozenset(
        path.parent.name for path in sources_dir.glob("*/*/SOURCE.yaml")
    )
    if compressed is not None:
        set_compression(downloads_dir, compressed=compressed)
    out = tmp_path / "out"
    parsed = tmp_path / "parsed"
    raw = tmp_path / "raw"
    native = tmp_path / "native"
    export_raw_sources(
        RawSourcesOptions(
            sources_dir=sources_dir,
            downloads_dir=downloads_dir,
            output_dir=raw,
            workers=workers,
            source_ids=declared,
        )
    )
    export_source_words(
        SourceWordsOptions(
            sources_dir=sources_dir,
            raw_dir=raw,
            output_dir=native,
            workers=workers,
            sources=tuple(sorted(declared)),
        )
    )
    # Stage 00c must be able to work with unavailable source archives.
    downloads_dir.rename(tmp_path / "hidden_downloads")
    parse_sources(
        ParsedSourcesOptions(
            sources_dir=sources_dir,
            source_words_dir=native,
            output_dir=parsed,
            workers=workers,
            source_ids=declared,
        )
    )
    closed_sample = parsed / "polish_wfn" / "sample_entries.tsv"
    assert len(closed_sample.read_text(encoding="utf-8").splitlines()) == 1
    open_sample = parsed / "sgjp" / "sample_entries.tsv"
    assert len(open_sample.read_text(encoding="utf-8").splitlines()) > 1
    collect_words(
        WordsOptions(
            sources_dir=sources_dir,
            downloads_dir=tmp_path / "absent",
            output_dir=out / "01",
            sample_modulus=1,
            workers=workers,
            parsed_sources_dir=parsed,
            aggregation_engine="duckdb" if workers > 1 else "python",
        )
    )
    build_word_relations(
        WordRelationsOptions(
            words_dir=out / "01",
            sources_dir=sources_dir,
            downloads_dir=tmp_path / "absent",
            output_dir=out / "02",
            inflection_sample_modulus=1,
            identity_sample_modulus=1,
            proper_name_sample_modulus=1,
            archaic_sample_modulus=1,
            dialect_sample_modulus=1,
            rare_sample_modulus=1,
            polimorf_conflict_sample_modulus=1,
            multi_lemma_sample_modulus=1,
            derivation_sample_modulus=1,
            ambiguous_sample_modulus=1,
            workers=workers,
            parsed_sources_dir=parsed,
        )
    )

    collect_base_lemmas(
        BaseLemmasOptions(
            words_dir=out / "01",
            sources_dir=sources_dir,
            output_dir=out / "03a",
            sample_modulus=1,
        )
    )

    segment_derivations(
        DerivationalSegmentationOptions(
            sources_dir=sources_dir,
            word_relations_dir=out / "02",
            output_dir=out / "03b",
            sample_modulus=1,
            alternation_sample_modulus=1,
        )
    )

    detect_compounds(
        CompoundDetectionOptions(
            sources_dir=sources_dir,
            derivations_seg_dir=out / "03b",
            word_relations_dir=out / "02",
            output_dir=out / "03c",
            sample_modulus=1,
        )
    )

    segment_inflections(
        InflectionalSegmentationOptions(
            sources_dir=sources_dir,
            word_relations_dir=out / "02",
            derivations_seg_dir=out / "03b",
            compounds_dir=out / "03c",
            output_dir=out / "03d",
            min_prefix_lemmas=1,
            min_clitic_lemmas=1,
            segmentation_sample_modulus=1,
            proper_sample_modulus=1,
            propagated_sample_modulus=1,
            adverb_sample_modulus=1,
            uninflected_sample_modulus=1,
            alternation_sample_modulus=1,
            non_alpha_sample_modulus=1,
        )
    )

    build_morph_inventory(
        MorphInventoryOptions(
            sources_dir=sources_dir,
            base_lemmas_dir=out / "03a",
            word_relations_dir=out / "02",
            derivations_seg_dir=out / "03b",
            compounds_dir=out / "03c",
            inflections_seg_dir=out / "03d",
            source_words_dir=native,
            output_dir=out / "04",
            word_sample_modulus=1,
            stem_sample_modulus=1,
        )
    )

    actual = {
        path.relative_to(out).as_posix(): digest(path)
        for path in sorted(out.rglob("*"))
        if path.is_file()
    }

    assert actual == json.loads(GOLDEN.read_text(encoding="utf-8"))
