"""JSON exporters of the ``raw_sources`` stage."""

import gzip
import json
from typing import TYPE_CHECKING

from polmorfex.functions import json_values

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path
    from typing import Any


def json_records(path: Path) -> Iterator[dict[str, Any]]:
    """Yield the records of a JSON or JSON Lines file."""
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    yield json.loads(line)
    else:
        yield from json_values(path)
