"""Named tuples of the derived-rows package."""

from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from polmorfex.pipeline.lifted_tables.row import Row


class DerivedRow(NamedTuple):
    """One derived row: its tag and the text around the base form.

    ``tag`` may refer to the groups of the pattern of the base tag.
    """

    tag: str
    prefix: str = ""
    suffix: str = ""


class BaseRule(NamedTuple):
    """The rows derived from each row whose whole tag matches."""

    pattern: str
    rows: tuple[DerivedRow, ...]


class KeptRow(NamedTuple):
    """A row to write, with the derived tags the source lacks."""

    key: str
    row: Row
    is_base: bool
    missing: tuple[str, ...]
