"""Stage 00b tables with one row for each token of a record.

A record of CCPL or NKJP1M is a sentence whose tokens sit in parallel
lists. Stage 00b gives each token a row of its own, with the position
of the record in Stage 00a (``sentence``, counted from 1 over all the
files of the source) and the number of the token in it
(``token_index``, from 1). Each cell of a token is one JSON value.

The cells that belong to the sentence and not to a token are kept in
one more row without ``token_index``, but only if the sentence has any
or has no tokens at all. Stage 00c puts the rows of a sentence back
together in ``read_raw_records``.
"""

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, NoReturn

from polmorfex.pipeline.lifted_tables import json_text

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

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
    other columns are cells of the sentence only.
    """

    columns: tuple[str, ...]
    positions: tuple[str, ...] = ()
    shared: tuple[str, ...] = ()

    def columns_of(self, columns: Sequence[str]) -> list[str]:
        """Return the columns of the rows of tokens."""
        return [RECORD, INDEX, *columns]

    def describe(self) -> dict[str, Any]:
        """Return what ``from_summary`` needs to read the rows."""
        return {
            SUMMARY_KEY: {
                "columns": list(self.columns),
                "positions": list(self.positions),
            }
        }

    @classmethod
    def from_summary(cls, summary: Mapping[str, Any]) -> TokenRows | None:
        """Return the rows described by a table summary, if any."""
        described = summary.get(SUMMARY_KEY)
        if described is None:
            return None
        return cls(tuple(described["columns"]), tuple(described["positions"]))

    def sentence_columns(self, columns: Sequence[str]) -> list[str]:
        """Return the columns of the sentences of token ``columns``."""
        return [name for name in columns if name not in {RECORD, INDEX}]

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
        base = {RECORD: str(number), INDEX: "", **dict.fromkeys(cells, "")}
        rows = []
        for position in range(size):
            row = {**base, INDEX: str(position + 1)}
            for name in self.shared:
                row[name] = cells[name]
            for name, values in lists.items():
                row[name] = json_text(values[position])
            for name, found in marked.items():
                row[name] = json_text(position in found)
            rows.append(row)
        own = {*self.columns, *self.positions}
        if size == 0 or any(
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

    def regroup(self, rows: Iterable[Mapping[str, str]]) -> dict[str, str]:
        """Return the cells of a sentence made of its ``rows``."""
        rows = list(rows)
        tokens = [row for row in rows if row[INDEX]]
        if len(rows) - len(tokens) > 1 or any(
            row[INDEX] != str(position)
            for position, row in enumerate(tokens, start=1)
        ):
            refuse(f"rows of sentence {rows[0][RECORD]} are out of order")
        cells: dict[str, str] = {}
        for name in self.sentence_columns(list(rows[0])):
            if name in self.columns:
                cells[name] = json_text([json.loads(r[name]) for r in tokens])
            elif name in self.positions:
                found = [
                    position
                    for position, row in enumerate(tokens)
                    if json.loads(row[name])
                ]
                cells[name] = json_text(found)
            else:
                cells[name] = next((r[name] for r in rows if r[name]), "")
        for name in (*self.columns, *self.positions):
            if cells.get(name) == "[]":
                cells[name] = ""
        return cells
