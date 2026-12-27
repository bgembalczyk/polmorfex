"""The rule that stores the shared cells of one table."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SharedCells:
    """The ``columns`` kept in ``table_name``.

    ``key_column`` is the column of the main table with the row number
    in the shared table, which does not store it. ``word_column`` is
    the column whose word puts a row of the shared table in the public
    sample.
    """

    table_name: str
    key_column: str
    columns: tuple[str, ...]
    word_column: str
