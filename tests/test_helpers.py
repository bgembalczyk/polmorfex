"""Helpers for building and checking test fixtures."""

from contextlib import ExitStack
from typing import TYPE_CHECKING

from polmorfex.core.io.functions import open_tsv
from polmorfex.core.source_flags import Capability, spec_of
from polmorfex.readers import READERS_BY_ID
from polmorfex.readers.lexical.parsers import parse_tab_rich

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence
    from pathlib import Path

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
