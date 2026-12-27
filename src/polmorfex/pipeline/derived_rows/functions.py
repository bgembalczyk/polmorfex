"""Functions of the derived-rows package."""

from typing import TYPE_CHECKING, Any

import msgspec

from polmorfex.pipeline.derived_rows.registry import DERIVED_ROWS

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence
    from pathlib import Path

    from polmorfex.pipeline.derived_rows.dataclasses import DerivedRowsSpec


def derived_rows_for(
    source: str, columns: Sequence[str]
) -> DerivedRowsSpec | None:
    """Return the rules of ``source`` if their columns are present."""
    spec = DERIVED_ROWS.get(source)
    if spec is None:
        return None
    needed = {spec.form_column, spec.tag_column, spec.key_column}
    return spec if needed <= set(columns) else None


def scattered_lines(
    paths: Sequence[Path], key_column: str
) -> Iterator[tuple[Path, bytes]]:
    """Yield the JSON lines of the keys that stand in several places.

    The keys are read alone, which is much faster than whole rows. The
    lines of one key come together, in the order of the files.
    """
    # The struct is made at run time, so its field has no static type.
    decoder: Any = msgspec.json.Decoder(
        msgspec.defstruct(
            "KeyOnly", [("key", str, "")], rename={"key": key_column}
        )
    )
    runs: dict[str, list[tuple[Path, int, int]]] = {}
    for path in paths:
        previous = None
        start = end = 0
        with path.open("rb") as handle:
            for line in handle:
                key: str = decoder.decode(line).key
                if key != previous:
                    if previous is not None:
                        runs.setdefault(previous, []).append(
                            (path, start, end)
                        )
                    previous, start = key, end
                end += len(line)
        if previous is not None:
            runs.setdefault(previous, []).append((path, start, end))
    for places in runs.values():
        if len(places) == 1:
            continue
        for path, start, end in places:
            with path.open("rb") as handle:
                handle.seek(start)
                for line in handle.read(end - start).splitlines():
                    yield path, line
