"""Rows of Stage 00b stored without what their tag already tells.

A source registers a ``RowCompaction``. The rules used are written to
the summary of the table, and ``read_compacted_records`` undoes them
from there, so reading does not depend on the name of the source.
"""

from dataclasses import asdict, dataclass
from typing import TYPE_CHECKING, Any, Self

from polmorfex.core.source_registry import SourceRegistry

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

# One key of the summary holds all the rules of this module.
ROW_COMPACTION_KEY = "row_compaction"
DEFAULT_VALUES_KEY = "default_values"
DERIVED_ROWS_KEY = "derived_rows"
LEXEMES_KEY = "lexemes"
_SHOWN_ROWS = 5


@dataclass(frozen=True, slots=True)
class DefaultValue:
    """The usual value of ``column``, stored as an empty cell.

    It is the default only for the tags whose first field is one of
    ``tag_classes``. There ``missing`` stands for a cell that is empty
    in the source. With other tags an empty cell is just empty.
    """

    column: str
    value: str
    tag_column: str
    tag_classes: tuple[str, ...]
    missing: str = "-"

    def applies_to(self, tag: str) -> bool:
        """Return whether rows with ``tag`` have the default."""
        return tag.partition(":")[0] in self.tag_classes

    def compact(self, value: str, tag: str) -> str:
        """Return the stored cell for ``value`` of the source."""
        if value == self.missing:
            msg = (
                f"Column {self.column!r} has a literal {value!r}, which"
                " is reserved for a missing value"
            )
            raise ValueError(msg)
        if self.applies_to(tag):
            return "" if value == self.value else value or self.missing
        if value:
            msg = f"Unexpected {self.column!r} {value!r} with tag {tag!r}"
            raise ValueError(msg)
        return ""

    def summary(self) -> dict[str, Any]:
        """Return the rule as metadata of the table."""
        entry = asdict(self)
        entry["tag_classes"] = list(self.tag_classes)
        return {entry.pop("column"): entry}

    @classmethod
    def from_metadata(cls, rules: Mapping[str, Any]) -> Self:
        """Return the rule from the stored ``rules`` of a table."""
        ((column, entry),) = rules[DEFAULT_VALUES_KEY].items()
        fields = {**entry, "tag_classes": tuple(entry["tag_classes"])}
        return cls(column=column, **fields)


@dataclass(frozen=True, slots=True)
class DerivedRow:
    """A row that follows from another one, and is not stored.

    Each row whose tag ends with ``base_suffix`` has a second one after
    it: ``prefix`` is added to the form, and the tag ends with
    ``derived_suffix``. The other cells are the same.
    """

    form_column: str
    prefix: str
    tag_column: str
    base_suffix: str
    derived_suffix: str

    def tag_of(self, tag: str) -> str:
        """Return the tag of the row derived from ``tag``, or ``""``."""
        stem = tag.removesuffix(self.base_suffix)
        return "" if stem == tag else stem + self.derived_suffix

    @classmethod
    def from_metadata(cls, rules: Mapping[str, Any]) -> Self:
        """Return the rule from the stored ``rules`` of a table."""
        entry = dict(rules[DERIVED_ROWS_KEY])
        del entry["rows"]
        return cls(**entry)


@dataclass(frozen=True, slots=True)
class LexemeTable:
    """Columns with the same cells in all the forms of a word.

    They are stored once, in the table ``name``, and the rows have only
    the ``key_column`` in the place of the first of them.
    """

    columns: tuple[str, ...]
    name: str = "lexemes"
    key_column: str = "lexeme_id"

    def stored_columns(self, columns: Sequence[str]) -> list[str]:
        """Return the columns of the rows, given those of the source."""
        first = self.columns[0]
        return [
            self.key_column if name == first else name
            for name in columns
            if name == first or name not in self.columns
        ]


@dataclass(frozen=True, slots=True)
class RowCompaction:
    """The rules that shorten the rows of one source.

    The table must have no duplicates if it has ``derived`` rows.
    """

    default: DefaultValue
    derived: DerivedRow
    lexemes: LexemeTable

    @property
    def columns(self) -> tuple[str, ...]:
        """Return the columns that the rules need."""
        return (
            self.default.column,
            self.default.tag_column,
            self.derived.form_column,
            self.derived.tag_column,
            *self.lexemes.columns,
        )


ROW_COMPACTIONS: SourceRegistry[RowCompaction] = SourceRegistry(
    "ROW_COMPACTIONS"
)


class RowCompactor:
    """Shortens the rows of one table while it is written."""

    def __init__(self, rules: RowCompaction) -> None:
        """Start a table with ``rules``."""
        self.rules = rules
        self.derived_rows = 0
        # Rows whose pair has not come yet, by the derived row. In
        # PoliMorf the two are at most a few hundred rows apart.
        self._unpaired: dict[tuple[str, ...], bool] = {}
        self._lexeme_ids: dict[tuple[str, ...], str] = {}

    @classmethod
    def of(cls, source: str, columns: Sequence[str]) -> Self | None:
        """Return the compactor of a table with ``columns``, if any."""
        rules = ROW_COMPACTIONS.get(source)
        if rules is None or not set(rules.columns) <= set(columns):
            return None
        return cls(rules)

    def _is_derived(self, row: dict[str, str]) -> bool:
        """Match ``row`` with its pair, and tell if it is derived."""
        rule = self.rules.derived
        tag = row[rule.tag_column]
        derived = tag.endswith(rule.derived_suffix)
        if derived:
            pair = tuple(row.values())
        elif derived_tag := rule.tag_of(tag):
            form = rule.prefix + row[rule.form_column]
            changed = {rule.form_column: form, rule.tag_column: derived_tag}
            pair = tuple({**row, **changed}.values())
        else:
            return False
        if self._unpaired.get(pair) is (not derived):
            del self._unpaired[pair]
        else:
            self._unpaired[pair] = derived
        self.derived_rows += derived
        return derived

    def finish(self) -> None:
        """Check that every derived row has its base, and vice versa."""
        if not self._unpaired:
            return
        rule = self.rules.derived
        problems = [
            f"{' '.join(filter(None, pair))!r} "
            + (
                f"has no {rule.base_suffix!r} row"
                if derived
                else f"is missing, but has a {rule.base_suffix!r} row"
            )
            for pair, derived in self._unpaired.items()
        ]
        msg = (
            f"{len(problems)} {rule.derived_suffix!r} rows cannot be"
            f" restored: {'; '.join(problems[:_SHOWN_ROWS])}"
        )
        raise ValueError(msg)

    def compact(self, row: dict[str, str]) -> dict[str, str] | None:
        """Return the stored form of ``row``, or None if derived."""
        if self._is_derived(row):
            return None
        default = self.rules.default
        value = default.compact(row[default.column], row[default.tag_column])
        return {**row, default.column: value}

    def intern_lexeme(self, row: dict[str, str]) -> tuple[str, ...]:
        """Give ``row`` its lexeme, and return the lexeme if new."""
        rule = self.rules.lexemes
        lexeme = tuple([row[name] for name in rule.columns])
        ids = self._lexeme_ids
        known = ids.get(lexeme)
        if known is None:
            known = ids[lexeme] = str(len(ids) + 1)
            row[rule.key_column] = known
            return known, *lexeme
        row[rule.key_column] = known
        return ()

    def summary(self) -> dict[str, Any]:
        """Return the metadata from which the rows are restored."""
        return {
            DEFAULT_VALUES_KEY: self.rules.default.summary(),
            DERIVED_ROWS_KEY: {
                **asdict(self.rules.derived),
                "rows": self.derived_rows,
            },
        }
