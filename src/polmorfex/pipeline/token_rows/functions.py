"""Functions of the ``token_rows`` stage."""

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, NoReturn

from polmorfex.pipeline.lifted_tables import json_text

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

SUMMARY_KEY = "token_rows"
RECORD = "sentence"
INDEX = "token_index"


def refuse(detail: str) -> NoReturn:
    """Refuse a row that the token rows would not keep."""
    msg = f"Row cannot be written as token rows: {detail}"
    raise ValueError(msg)


@dataclass(frozen=True, slots=True)
class TokenRows:
    """How the cells of a sentence become rows of tokens.

    ``columns`` hold JSON lists with one element for each token.
    ``positions`` hold JSON lists of the numbers (from 0) of the
    tokens they mark, and become a JSON boolean for each token.
    ``shared`` columns are copied to every row of the sentence. The
    other columns are cells of the sentence only. Rows that are not
    ``numbered`` have neither the ``sentence`` nor the ``token_index``
    column: the order of the rows is all that is left of them, and a
    sentence that has no tokens and no cells of its own has no row.
    """

    columns: tuple[str, ...]
    positions: tuple[str, ...] = ()
    shared: tuple[str, ...] = ()
    numbered: bool = True

    def columns_of(self, columns: Sequence[str]) -> list[str]:
        """Return the columns of the rows of tokens."""
        return [RECORD, INDEX, *columns] if self.numbered else list(columns)

    def describe(self) -> dict[str, Any]:
        """Return what ``from_summary`` needs to read the rows."""
        return {
            SUMMARY_KEY: {
                "columns": list(self.columns),
                "positions": list(self.positions),
                "numbered": self.numbered,
            }
        }

    @classmethod
    def from_summary(cls, summary: Mapping[str, Any]) -> TokenRows | None:
        """Return the rows described by a table summary, if any."""
        described = summary.get(SUMMARY_KEY)
        if described is None:
            return None
        return cls(
            tuple(described["columns"]),
            tuple(described["positions"]),
            numbered=described.get("numbered", True),
        )

    def explode(
        self, cells: Mapping[str, str], number: int
    ) -> list[dict[str, str]]:
        """Return the rows of the sentence ``number`` in ``cells``."""
        lists = {
            name: self.listed(cells, name)
            for name in self.columns
            if name in cells
        }
        sizes = {len(values) for values in lists.values()}
        if len(sizes) != 1:
            refuse(f"tokens of unequal numbers in sentence {number}")
        size = sizes.pop()
        marked = {
            name: self.marked(cells, name, size)
            for name in self.positions
            if name in cells
        }
        base = dict.fromkeys(cells, "")
        if self.numbered:
            base = {RECORD: str(number), INDEX: "", **base}
        rows = []
        for position in range(size):
            row = {**base}
            if self.numbered:
                row[INDEX] = str(position + 1)
            for name in self.shared:
                row[name] = cells[name]
            for name, values in lists.items():
                row[name] = json_text(values[position])
            for name, found in marked.items():
                row[name] = json_text(position in found)
            rows.append(row)
        own = {*self.columns, *self.positions}
        if (size == 0 and self.numbered) or any(
            cells[name] for name in cells if name not in own | set(self.shared)
        ):
            rows.append(
                {
                    **base,
                    **{
                        name: value
                        for name, value in cells.items()
                        if name not in own
                    },
                }
            )
        return rows

    @staticmethod
    def listed(cells: Mapping[str, str], name: str) -> list[Any]:
        """Return the list in the cell ``name``, or ``[]`` if empty."""
        if not cells[name]:
            return []
        values = json.loads(cells[name])
        if not isinstance(values, list) or not values:
            refuse(f"{name} is not a list with elements")
        return values

    @classmethod
    def marked(
        cls, cells: Mapping[str, str], name: str, size: int
    ) -> set[int]:
        """Return the tokens marked by the cell ``name``."""
        found = cls.listed(cells, name)
        if len(set(found)) != len(found) or any(
            type(number) is not int or not 0 <= number < size
            for number in found
        ):
            refuse(f"{name} marks a token twice or outside the sentence")
        return set(found)
