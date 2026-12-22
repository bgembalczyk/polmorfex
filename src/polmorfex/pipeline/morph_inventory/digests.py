"""Digests of the upstream tables used by morph inventory builds."""

from typing import TYPE_CHECKING

from polmorfex.core.io import manifest_sha256
from polmorfex.core.paths import (
    ADVERB_SEGMENTATIONS_FILENAME,
    AMBIGUOUS_FILENAME,
    BASE_LEMMAS_DIRNAME,
    COMPOUNDS_DIRNAME,
    COMPOUNDS_O_FILENAME,
    DERIVATIONAL_SEG_DIRNAME,
    DERIVATIONS_FILENAME,
    IDENTITY_FORMS_FILENAME,
    INFLECTION_SEGMENTATIONS_FILENAME,
    INFLECTIONAL_SEG_DIRNAME,
    INFLECTIONS_FILENAME,
    LEMMAS_FILENAME,
    NO_CUT_FILENAME,
    PARSED_SOURCES_DIRNAME,
    PREFIX_SEGMENTATIONS_FILENAME,
    PREFIX_SUFFIX_SEGMENTATIONS_FILENAME,
    PROPER_INFLECTION_SEGMENTATIONS_FILENAME,
    PROPER_NAME_INFLECTIONS_FILENAME,
    SUFFIX_SEGMENTATIONS_FILENAME,
    UNINFLECTED_WORDS_FILENAME,
    WORD_RELATIONS_DIRNAME,
)
from polmorfex.pipeline.manual_segmentations import boundary_tables

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.pipeline.morph_inventory.dataclasses import (
        MorphInventoryOptions,
    )


def upstream_digests(
    opts: MorphInventoryOptions,
) -> dict[str, dict[str, object]]:
    """Return the digests of the upstream tables the inventory used."""
    inputs: list[tuple[str, Path]] = [
        (
            f"{BASE_LEMMAS_DIRNAME}/{LEMMAS_FILENAME}",
            opts.base_lemmas_dir / LEMMAS_FILENAME,
        ),
        (
            f"{WORD_RELATIONS_DIRNAME}/{INFLECTIONS_FILENAME}",
            opts.word_relations_dir / INFLECTIONS_FILENAME,
        ),
        (
            f"{WORD_RELATIONS_DIRNAME}/{PROPER_NAME_INFLECTIONS_FILENAME}",
            opts.word_relations_dir / PROPER_NAME_INFLECTIONS_FILENAME,
        ),
        (
            f"{WORD_RELATIONS_DIRNAME}/{IDENTITY_FORMS_FILENAME}",
            opts.word_relations_dir / IDENTITY_FORMS_FILENAME,
        ),
        (
            f"{WORD_RELATIONS_DIRNAME}/{DERIVATIONS_FILENAME}",
            opts.word_relations_dir / DERIVATIONS_FILENAME,
        ),
        (
            f"{WORD_RELATIONS_DIRNAME}/{AMBIGUOUS_FILENAME}",
            opts.word_relations_dir / AMBIGUOUS_FILENAME,
        ),
        (
            f"{DERIVATIONAL_SEG_DIRNAME}/{PREFIX_SEGMENTATIONS_FILENAME}",
            opts.derivations_seg_dir / PREFIX_SEGMENTATIONS_FILENAME,
        ),
        (
            f"{DERIVATIONAL_SEG_DIRNAME}/{SUFFIX_SEGMENTATIONS_FILENAME}",
            opts.derivations_seg_dir / SUFFIX_SEGMENTATIONS_FILENAME,
        ),
        (
            f"{DERIVATIONAL_SEG_DIRNAME}/{PREFIX_SUFFIX_SEGMENTATIONS_FILENAME}",
            opts.derivations_seg_dir / PREFIX_SUFFIX_SEGMENTATIONS_FILENAME,
        ),
        (
            f"{DERIVATIONAL_SEG_DIRNAME}/{NO_CUT_FILENAME}",
            opts.derivations_seg_dir / NO_CUT_FILENAME,
        ),
        (
            f"{COMPOUNDS_DIRNAME}/{COMPOUNDS_O_FILENAME}",
            opts.compounds_dir / COMPOUNDS_O_FILENAME,
        ),
        (
            f"{INFLECTIONAL_SEG_DIRNAME}/{INFLECTION_SEGMENTATIONS_FILENAME}",
            opts.inflections_seg_dir / INFLECTION_SEGMENTATIONS_FILENAME,
        ),
        (
            (
                f"{INFLECTIONAL_SEG_DIRNAME}/"
                f"{PROPER_INFLECTION_SEGMENTATIONS_FILENAME}"
            ),
            opts.inflections_seg_dir
            / PROPER_INFLECTION_SEGMENTATIONS_FILENAME,
        ),
        (
            f"{INFLECTIONAL_SEG_DIRNAME}/{ADVERB_SEGMENTATIONS_FILENAME}",
            opts.inflections_seg_dir / ADVERB_SEGMENTATIONS_FILENAME,
        ),
        (
            f"{INFLECTIONAL_SEG_DIRNAME}/{UNINFLECTED_WORDS_FILENAME}",
            opts.inflections_seg_dir / UNINFLECTED_WORDS_FILENAME,
        ),
    ]
    if opts.parsed_sources_dir is not None:
        inputs.extend(
            (f"{PARSED_SOURCES_DIRNAME}/{source}/{path.name}", path)
            for source, path in boundary_tables(
                opts.parsed_sources_dir
            ).items()
        )
    return {
        label: {
            "bytes": path.stat().st_size,
            "sha256": manifest_sha256(path),
        }
        for label, path in inputs
        if path.is_file()
    }
