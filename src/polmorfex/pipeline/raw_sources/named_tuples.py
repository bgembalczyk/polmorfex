"""Named tuples of the ``raw_sources`` stage."""

from typing import NamedTuple


class ExportedJob(NamedTuple):
    """Summary returned by one raw export job.

    ``label`` names the tables by the declared path of the input, or by
    the source for a split source. ``inputs`` maps each declared path
    to its checksum, size, and declared checksum.
    """

    source: str
    label: str
    tables: dict[str, dict[str, object]]
    rows: int
    inputs: dict[str, dict[str, object]]
