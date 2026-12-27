"""Dropping the derived rows from the rows of one table."""

import re
from dataclasses import dataclass, field
from itertools import groupby
from operator import itemgetter
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.derived_rows.dataclasses import (
    DerivedFamily,
    DerivedRowsSpec,
    FamilyStats,
)
from polmorfex.pipeline.derived_rows.named_tuples import KeptRow
from polmorfex.pipeline.derived_rows.tag_rules import TagRules

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence

    from polmorfex.pipeline.lifted_tables.row import Row
    from polmorfex.pipeline.source_words.source_row import SourceRow


@dataclass(slots=True)
class RowFolder:
    """Drop the derived rows from the rows of one table.

    The rows of a key are compared as a whole. Keys whose rows do not
    stand together are found beforehand, so that only one run of rows
    and those few keys are in memory.
    """

    spec: DerivedRowsSpec
    columns: Sequence[str]
    scattered: dict[str, list[Row]]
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
