"""Leave out the rows that follow from other rows of the same table.

A family of rules makes rows out of base rows: the tag of a base row
gives the tags of its derived rows and what to put around its form,
and the other cells are the same. Stage 00b does not write a source row
that the rules make; reading makes it again, after its base row. The
rules are written to ``SUMMARY.yaml``, so reading needs nothing else.

The rules need not hold everywhere. A derived row the source does not
have is an exception, listed in a table by its base row and tag. A
source row that no base row gives stays in the table. A ``strict``
family allows neither: the export stops.
"""

import re
from dataclasses import dataclass, field
from itertools import groupby
from operator import itemgetter
from typing import TYPE_CHECKING, Any, NamedTuple

import msgspec

from polmorfex.core.io import read_tsv_batches_arrow, str_column
from polmorfex.core.source_registry import SourceRegistry
from polmorfex.pipeline.form_cleanup import resolve_dictionary_path
from polmorfex.pipeline.lifted_tables.row import Row

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
    from pathlib import Path

    from polmorfex.pipeline.source_words.source_row import SourceRow
    from polmorfex.pipeline.word_extraction.types import ScatteredRows

DERIVED_ROWS_KEY = "derived_row_families"
EXCEPTIONS_TABLE = "derived_rows_exceptions"
EXCEPTIONS_COLUMNS = ("record_row", "tag")
EXCEPTIONS_FILE_KEY = "exceptions_file"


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


@dataclass(frozen=True, slots=True)
class DerivedFamily:
    """Rules whose derived rows have the tags ``derived_pattern``."""

    name: str
    derived_pattern: str
    rules: tuple[BaseRule, ...]
    strict: bool = False


@dataclass(frozen=True, slots=True)
class DerivedRowsSpec:
    """The families of a source and the columns they work on.

    The rows of one value of ``key_column`` mostly stand together, and
    a derived row always has the same value as its base row.
    """

    form_column: str
    tag_column: str
    key_column: str
    families: tuple[DerivedFamily, ...]


DERIVED_ROWS: SourceRegistry[DerivedRowsSpec] = SourceRegistry("DERIVED_ROWS")


def derived_rows_for(
    source: str, columns: Sequence[str]
) -> DerivedRowsSpec | None:
    """Return the rules of ``source`` if their columns are present."""
    spec = DERIVED_ROWS.get(source)
    if spec is None:
        return None
    needed = {spec.form_column, spec.tag_column, spec.key_column}
    return spec if needed <= set(columns) else None


class TagRules:
    """The rows derived from a tag, worked out once for each tag."""

    def __init__(self, rules: Iterable[BaseRule]) -> None:
        """Compile the patterns of the ``rules``."""
        self._rules = tuple(
            (re.compile(rule.pattern), rule.rows) for rule in rules
        )
        self._known: dict[str, tuple[DerivedRow, ...]] = {}

    def rows_of(self, tag: str) -> tuple[DerivedRow, ...]:
        """Return the rows derived from a row with ``tag``."""
        known = self._known.get(tag)
        if known is None:
            known = self._known[tag] = tuple(self._derive(tag))
        return known

    def _derive(self, tag: str) -> Iterator[DerivedRow]:
        for pattern, rows in self._rules:
            match = pattern.fullmatch(tag)
            if match is None:
                continue
            for row in rows:
                derived = match.expand(row.tag)
                if any(base.fullmatch(derived) for base, _ in self._rules):
                    msg = f"Derived tag {derived!r} is itself a base tag"
                    raise ValueError(msg)
                yield row._replace(tag=derived)


class KeptRow(NamedTuple):
    """A row to write, with the derived tags the source lacks."""

    key: str
    row: Row
    is_base: bool
    missing: tuple[str, ...]


@dataclass(slots=True)
class FamilyStats:
    """What became of the derived rows of one family."""

    left_out: int = 0
    exceptions: int = 0
    without_base: int = 0


@dataclass(slots=True)
class RowFolder:
    """Drop the derived rows from the rows of one table.

    The rows of a key are compared as a whole. Keys whose rows do not
    stand together are found beforehand, so that only one run of rows
    and those few keys are in memory.
    """

    spec: DerivedRowsSpec
    columns: Sequence[str]
    scattered: ScatteredRows
    deduplicate: bool = False
    # Rows which leave the table whole: they are not paired.
    aside: Callable[[Row], bool] | None = None
    duplicates: int = 0
    stats: dict[str, FamilyStats] = field(default_factory=dict)
    _tags: TagRules = field(init=False)
    _rest: Callable[[Row], tuple[str, ...]] = field(init=False)
    _families: dict[str, DerivedFamily | None] = field(init=False)

    def __post_init__(self) -> None:
        """Prepare the rules and the comparison of the other cells."""
        spec = self.spec
        self._tags = TagRules(
            rule for family in spec.families for rule in family.rules
        )
        others = [
            name
            for name in self.columns
            if name not in {spec.form_column, spec.tag_column}
        ]
        # A repeated name makes ``itemgetter`` always return a tuple.
        self._rest = itemgetter(spec.key_column, *others)
        self._families = {}
        self.stats = {family.name: FamilyStats() for family in spec.families}

    def fold(self, rows: Iterable[SourceRow]) -> Iterator[KeptRow]:
        """Yield the rows to write, in the order of the source."""
        key_column = self.spec.key_column
        plans = {
            key: iter(
                self._plan(self._staying(self._first_of_each(members, set())))
            )
            for key, members in self.scattered.items()
        }
        # Equal rows have one key, so only the rows of a key that stands
        # in several places must be remembered.
        seen: dict[str, set[tuple[str, ...]]] = {key: set() for key in plans}
        for key, run in groupby(rows, key=lambda item: item.row[key_column]):
            members = list(run)
            if self.deduplicate:
                new = self._first_of_each(
                    [item.row for item in members], seen.get(key, set())
                )
                self.duplicates += len(members) - len(new)
                kept = {id(row) for row in new}
                members = [item for item in members if id(item.row) in kept]
            aside = [
                self.aside is not None and self.aside(item.row)
                for item in members
            ]
            plan = plans.get(key)
            if plan is None:
                staying = zip(members, aside, strict=True)
                plan = iter(
                    self._plan([item.row for item, out in staying if not out])
                )
            for item, out in zip(members, aside, strict=True):
                if out:
                    yield KeptRow(
                        item.key, item.row, is_base=False, missing=()
                    )
                    continue
                missing = next(plan)
                if missing is not None:
                    is_base = bool(
                        self._tags.rows_of(item.row[self.spec.tag_column])
                    )
                    yield KeptRow(item.key, item.row, is_base, missing)

    def _staying(self, rows: list[Row]) -> list[Row]:
        """Return the rows which are not set aside."""
        if self.aside is None:
            return rows
        return [row for row in rows if not self.aside(row)]

    def _first_of_each(
        self, rows: list[Row], seen: set[tuple[str, ...]]
    ) -> list[Row]:
        """Return the rows not yet ``seen``, if duplicates go."""
        if not self.deduplicate:
            return rows
        new: list[Row] = []
        for row in rows:
            cells = tuple(row.values())
            if cells not in seen:
                seen.add(cells)
                new.append(row)
        return new

    def _plan(self, rows: list[Row]) -> list[tuple[str, ...] | None]:
        """Return the missing tags of each row, or None to drop it."""
        form, tag = self.spec.form_column, self.spec.tag_column
        wanted: dict[tuple[str, str, tuple[str, ...]], list[int]] = {}
        for number, row in enumerate(rows):
            for derived in self._tags.rows_of(row[tag]):
                made = (
                    f"{derived.prefix}{row[form]}{derived.suffix}",
                    derived.tag,
                    self._rest(row),
                )
                wanted.setdefault(made, []).append(number)
        plan: list[tuple[str, ...] | None] = [()] * len(rows)
        for number, row in enumerate(rows):
            family = self._family_of(row[tag])
            if family is None:
                continue
            made = (row[form], row[tag], self._rest(row))
            if bases := wanted.get(made):
                bases.pop(0)
                plan[number] = None
                self.stats[family.name].left_out += 1
                continue
            if family.strict:
                msg = f"No base row of {family.name!r} for the row {row}"
                raise ValueError(msg)
            self.stats[family.name].without_base += 1
        for (_, derived_tag, _), bases in wanted.items():
            for number in bases:
                self._count_exception(derived_tag, rows[number])
                plan[number] = (*(plan[number] or ()), derived_tag)
        return plan

    def _family_of(self, tag: str) -> DerivedFamily | None:
        """Return the family whose derived rows have ``tag``."""
        if tag not in self._families:
            self._families[tag] = next(
                (
                    family
                    for family in self.spec.families
                    if re.fullmatch(family.derived_pattern, tag)
                ),
                None,
            )
        return self._families[tag]

    def _count_exception(self, tag: str, base: Mapping[str, str]) -> None:
        """Count a derived row the source lacks, if that is allowed."""
        family = self._family_of(tag)
        if family is None:
            msg = f"Derived tag {tag!r} belongs to no family"
            raise ValueError(msg)
        if family.strict:
            msg = f"No {tag!r} row of {family.name!r} for the row {base}"
            raise ValueError(msg)
        self.stats[family.name].exceptions += 1

    def metadata(self) -> dict[str, Any]:
        """Describe the rules and their use for ``SUMMARY.yaml``."""
        return {
            "form_column": self.spec.form_column,
            "tag_column": self.spec.tag_column,
            "rows": sum(stats.left_out for stats in self.stats.values()),
            "families": {
                family.name: {
                    "rows": self.stats[family.name].left_out,
                    "exceptions": self.stats[family.name].exceptions,
                    "rows_without_base": self.stats[family.name].without_base,
                    "rules": [
                        {
                            "pattern": rule.pattern,
                            "rows": [
                                {
                                    name: value
                                    for name, value in row._asdict().items()
                                    if value
                                }
                                for row in rule.rows
                            ],
                        }
                        for rule in family.rules
                    ],
                }
                for family in self.spec.families
            },
        }


def scattered_lines(
    paths: Sequence[Path], key_column: str
) -> Iterator[tuple[Path, bytes]]:
    """Yield the JSON lines of the keys that stand in several places.

    The keys are read alone, which is much faster than whole rows. The
    lines of one key come together, in the order of the files.
    """
    # The struct is made at run time, so its field has no static type.
    decoder: Any = msgspec.json.Decoder(
        msgspec.defstruct(
            "KeyOnly", [("key", str, "")], rename={"key": key_column}
        )
    )
    runs: dict[str, list[tuple[Path, int, int]]] = {}
    for path in paths:
        previous = None
        start = end = 0
        with path.open("rb") as handle:
            for line in handle:
                key: str = decoder.decode(line).key
                if key != previous:
                    if previous is not None:
                        runs.setdefault(previous, []).append(
                            (path, start, end)
                        )
                    previous, start = key, end
                end += len(line)
        if previous is not None:
            runs.setdefault(previous, []).append((path, start, end))
    for places in runs.values():
        if len(places) == 1:
            continue
        for path, start, end in places:
            with path.open("rb") as handle:
                handle.seek(start)
                for line in handle.read(end - start).splitlines():
                    yield path, line


class DerivedRowRestorer:
    """Make the left out rows of one table again."""

    def __init__(self, table_path: Path, summary: Mapping[str, Any]) -> None:
        """Load the rules and the exceptions of the table."""
        meta = summary[DERIVED_ROWS_KEY]
        self._form = str(meta["form_column"])
        self._tag = str(meta["tag_column"])
        self._tags = TagRules(
            BaseRule(
                rule["pattern"],
                tuple(DerivedRow(**row) for row in rule["rows"]),
            )
            for family in meta["families"].values()
            for rule in family["rules"]
        )
        self._missing: dict[int, set[str]] = {}
        if table := meta.get(EXCEPTIONS_FILE_KEY):
            path = resolve_dictionary_path(
                table_path, str(summary["path"]), str(table["path"])
            )
            for batch in read_tsv_batches_arrow(path, EXCEPTIONS_COLUMNS):
                for number, tag in zip(
                    *(str_column(batch, name) for name in EXCEPTIONS_COLUMNS),
                    strict=True,
                ):
                    self._missing.setdefault(int(number), set()).add(tag)

    def rows_of(self, position: int, cells: Row) -> Iterator[Row]:
        """Yield the rows derived from the table row ``position``."""
        derived_rows = self._tags.rows_of(cells[self._tag])
        if not derived_rows:
            return
        missing = self._missing.get(position, ())
        for derived in derived_rows:
            if derived.tag in missing:
                continue
            made = Row(cells)
            made[self._form] = (
                f"{derived.prefix}{cells[self._form]}{derived.suffix}"
            )
            made[self._tag] = derived.tag
            yield made
