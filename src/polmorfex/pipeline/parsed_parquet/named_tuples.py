"""Named tuples of the ``parsed_parquet`` module."""

from typing import NamedTuple


class Written(NamedTuple):
    """The rows of a written table, and the columns it kept."""

    rows: int
    columns: tuple[str, ...]
