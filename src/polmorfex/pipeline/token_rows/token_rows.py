"""The ``TokenRows`` class."""

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from polmorfex.core.io import json_text
from polmorfex.pipeline.constants import (
    SENTENCE_START_COLUMN,
    TOKEN_INDEX_COLUMN,
    TOKEN_RECORD_COLUMN,
    TOKEN_ROWS_SUMMARY_KEY,
)
from polmorfex.pipeline.lifted_tables.row import Row

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence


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

    ``starts`` rows are numbered too, but only the first token of each
    sentence is marked, in ``sentence_start``. Every sentence must then
    have a token and no cells of its own.
    """

    columns: tuple[str, ...]
    positions: tuple[str, ...] = ()
    shared: tuple[str, ...] = ()
    numbered: bool = True
    starts: bool = False

    def columns_of(self, columns: Sequence[str]) -> list[str]:
        """Return the columns of the rows of tokens."""
        if self.starts:
            return [SENTENCE_START_COLUMN, *columns]
        return (
            [TOKEN_RECORD_COLUMN, TOKEN_INDEX_COLUMN, *columns]
            if self.numbered
            else list(columns)
        )

    def describe(self) -> dict[str, Any]:
        """Return what ``from_summary`` needs to read the rows."""
        described: dict[str, Any] = {
            "columns": list(self.columns),
            "positions": list(self.positions),
            "numbered": self.numbered,
        }
        if self.starts:
            described["starts"] = True
        return {TOKEN_ROWS_SUMMARY_KEY: described}

    @classmethod
    def from_summary(cls, summary: Mapping[str, Any]) -> TokenRows | None:
        """Return the rows described by a table summary, if any."""
        described = summary.get(TOKEN_ROWS_SUMMARY_KEY)
        if described is None:
            return None
        return cls(
            tuple(described["columns"]),
            tuple(described["positions"]),
            numbered=described.get("numbered", True),
            starts=described.get("starts", False),
        )

    def explode(self, cells: Mapping[str, str], number: int) -> list[Row]:
        """Return the rows of the sentence ``number`` in ``cells``."""
        lists = {
            name: self.listed(cells, name)
            for name in self.columns
            if name in cells
        }
        sizes = {len(values) for values in lists.values()}
        if len(sizes) != 1:
            msg = (
                "Row cannot be written as token rows: "
                f"tokens of unequal numbers in sentence {number}"
            )
            raise ValueError(msg)
        size = sizes.pop()
        marked = {
            name: self.marked(cells, name, size)
            for name in self.positions
            if name in cells
        }
        own = {*self.columns, *self.positions}
        extra = self._has_extra(cells, size, number)
        base = dict.fromkeys(cells, "")
        if self.starts:
            base = {SENTENCE_START_COLUMN: "", **base}
        elif self.numbered:
            base = {
                TOKEN_RECORD_COLUMN: str(number),
                TOKEN_INDEX_COLUMN: "",
                **base,
            }
        rows: list[Row] = []
        for position in range(size):
            row = Row({**base})
            row.update(self._place(position))
            for name in self.shared:
                row[name] = cells[name]
            for name, values in lists.items():
                row[name] = json_text(values[position])
            for name, found in marked.items():
                row[name] = json_text(position in found)
            rows.append(row)
        if (size == 0 and self.numbered) or extra:
            rows.append(
                Row(
                    {
                        **base,
                        **{
                            name: value
                            for name, value in cells.items()
                            if name not in own
                        },
                    }
                )
            )
        return rows

    def _place(self, position: int) -> dict[str, str]:
        """Return the cell which places the token in its sentence."""
        if self.starts:
            return {SENTENCE_START_COLUMN: "" if position else "1"}
        if self.numbered:
            return {TOKEN_INDEX_COLUMN: str(position + 1)}
        return {}

    def _has_extra(
        self, cells: Mapping[str, str], size: int, number: int
    ) -> bool:
        """Tell if the sentence has cells that no token row holds.

        A ``starts`` table cannot hold them, or an empty sentence.
        """
        own = {*self.columns, *self.positions, *self.shared}
        extra = any(cells[name] for name in cells if name not in own)
        if self.starts and (not size or extra):
            msg = (
                "Row cannot be written as token rows: "
                f"sentence {number} has no tokens or cells of its own"
            )
            raise ValueError(msg)
        return extra

    @staticmethod
    def listed(cells: Mapping[str, str], name: str) -> list[Any]:
        """Return the list in the cell ``name``, or ``[]`` if empty."""
        if not cells[name]:
            return []
        values = json.loads(cells[name])
        if not isinstance(values, list) or not values:
            msg = (
                "Row cannot be written as token rows: "
                f"{name} is not a list with elements"
            )
            raise ValueError(msg)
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
            msg = (
                "Row cannot be written as token rows: "
                f"{name} marks a token twice or outside the sentence"
            )
            raise ValueError(msg)
        return set(found)


@dataclass(slots=True)
class SentenceNumbers:
    """Number the rows of a ``starts`` table, in their order."""

    sentence: int = 0
    token: int = 0

    def restore_into(self, cells: dict[str, str]) -> None:
        """Replace the sentence mark of ``cells`` with the numbers."""
        mark = cells.pop(SENTENCE_START_COLUMN)
        if mark == "1":
            self.sentence, self.token = self.sentence + 1, 0
        elif mark or not self.sentence:
            msg = f"Bad {SENTENCE_START_COLUMN!r} cell {mark!r}"
            raise ValueError(msg)
        self.token += 1
        cells[TOKEN_RECORD_COLUMN] = str(self.sentence)
        cells[TOKEN_INDEX_COLUMN] = str(self.token)
