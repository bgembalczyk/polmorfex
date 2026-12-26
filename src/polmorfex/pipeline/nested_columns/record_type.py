"""The record type of the nested-columns package."""

from typing import Protocol


class RecordType(Protocol):
    """A ``NamedTuple`` class that builds its values from fields."""

    def __call__(self, **fields: object) -> object:
        """Build a record from its field values."""
        ...
