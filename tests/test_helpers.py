"""Helpers for building and checking test fixtures."""

from contextlib import ExitStack
from pathlib import Path
from tempfile import mkdtemp
from typing import TYPE_CHECKING

from polmorfex.core.io.functions import open_tsv
from polmorfex.core.source_flags import Capability, spec_of
from polmorfex.pipeline.parsed_sources import (
    ParsedSourcesOptions,
    parse_sources,
)
from polmorfex.pipeline.raw_sources import (
    RawSourcesOptions,
    export_raw_sources,
)
from polmorfex.pipeline.source_words import (
    SourceWordsOptions,
    export_source_words,
)
from polmorfex.readers import READERS, READERS_BY_ID
from polmorfex.readers.lexical.parsers import parse_tab_rich
from polmorfex.sources import find_manifest

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence

    from polmorfex.readers import Reader


def get_reader(source_id: str) -> type[Reader]:
    """Return the ``Reader`` subclass registered for ``source_id``."""
    try:
        return READERS_BY_ID[source_id]
    except KeyError as exc:
        msg = f"No reader registered for source '{source_id}'"
        raise KeyError(msg) from exc


def write_tsv(path: Path, columns: Sequence[str], rows: Iterable[str]) -> None:
    """Write a header and tab-separated rows."""
    with ExitStack() as stack:
        out = open_tsv(stack, path, columns)
        out.writelines(f"{row}\n" for row in rows)


def data_kinds(source_ids: Iterable[str]) -> dict[str, list[str]]:
    """Map each kind of data to the chosen sources that provide it."""
    chosen = sorted(source_ids)
    return {
        capability.value: [
            source_id
            for source_id in chosen
            if capability in spec_of(source_id).capabilities
        ]
        for capability in Capability
    }


def parse_tab_annotated(
    lines_iter: Iterable[str],
) -> Iterator[tuple[str, list[str], int]]:
    """Parse Morfeusz rows with POS and proper-name metadata flags."""
    for form, lemmas, meta, _ in parse_tab_rich(lines_iter):
        yield form, lemmas, meta


def stage_fixture(sources: Path, downloads: Path, root: Path) -> Path:
    """Build normalized input from fixture source files."""
    work = Path(mkdtemp(prefix="stage-fixture-", dir=root))
    ids = frozenset(
        path.parent.name for path in sources.glob("*/*/SOURCE.yaml")
    )
    export_raw_sources(
        RawSourcesOptions(
            sources_dir=sources,
            downloads_dir=downloads,
            output_dir=work / "raw",
            workers=1,
            source_ids=ids,
        )
    )
    export_source_words(
        SourceWordsOptions(
            sources_dir=sources,
            raw_dir=work / "raw",
            output_dir=work / "native",
            workers=1,
        )
    )
    parse_sources(
        ParsedSourcesOptions(
            sources_dir=sources,
            source_words_dir=work / "native",
            output_dir=work / "parsed",
            workers=1,
            source_ids=ids,
        )
    )
    return work / "parsed"


def reader_inputs(
    sources_dir: Path,
    downloads_dir: Path,
    workers: int,
    source_ids: frozenset[str] | None = None,
) -> list[tuple[str, Reader]]:
    """Build ``(source_id, reader)`` pairs for all present manifests."""
    inputs: list[tuple[str, Reader]] = []
    for reader_cls in READERS:
        if source_ids is not None and reader_cls.source_id not in source_ids:
            continue
        if not any(sources_dir.glob(f"*/{reader_cls.source_id}/SOURCE.yaml")):
            continue
        manifest = find_manifest(sources_dir, reader_cls.source_id)
        inputs.extend(
            (reader_cls.source_id, reader)
            for reader in reader_cls.from_manifest(
                manifest, downloads_dir, workers
            )
        )
    return inputs
