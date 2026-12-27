"""The uw_listed sidecar: repeats, missing values and deferrals."""

import json
from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.pipeline.item_deferral import DeferredItem

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence


from polmorfex.source_modules.obserwatorium_uw.cleanup.constants import (
    DEFINITION_FORM_REASON,
    ENTRY_REFERENCES,
    EXAMPLES_TABLE,
    FORMS_TABLE,
    HEADWORD_WITH_HOMONYM_REASON,
    MISSING_URL_REASON,
    MISSING_YEAR_REASON,
    OPTIONAL_COLUMNS,
    OPTIONAL_FIELD_REASON,
    REFERENCES_TABLE,
    REPEATED_HEADWORD_REASON,
    REPEATED_TEXT_REASON,
    REPEATED_URL_REASON,
    REPEATED_VARIANT_REASON,
    TAGS,
    TARGET_WITH_HOMONYM_REASON,
    TARGET_WITH_SENSE_REASON,
    VARIANTS_TABLE,
    YEAR_COLUMNS,
)
from polmorfex.source_modules.obserwatorium_uw.cleanup.records import (
    _example_items,
    _reference_items,
)
from polmorfex.source_modules.obserwatorium_uw.cleanup.references import (
    _Target,
)
from polmorfex.source_modules.obserwatorium_uw.cleanup.text import (
    _value,
    split_homonym,
)


def _repeated(values: Iterable[str]) -> frozenset[str]:
    """Return the non-empty values which occur more than once."""
    counts = Counter(value for value in values if value)
    return frozenset(value for value, count in counts.items() if count > 1)


@dataclass(frozen=True, slots=True)
class UwListed:
    """The listed conditions, with the values which repeat today."""

    headwords: frozenset[str]
    redirect_headwords: frozenset[str]
    variants: frozenset[str]
    texts: frozenset[str]
    urls: frozenset[str]

    def record_hit(
        self, cells: Mapping[str, str], *, redirect: bool
    ) -> tuple[str, tuple[str, ...]]:
        """Return why a cleaned record or redirect is deferred."""
        headword, homonym = split_homonym(_value(cells, "headword"))
        words = self.redirect_headwords if redirect else self.headwords
        found: tuple[tuple[str, tuple[str, ...], bool], ...]
        shared = (
            (REPEATED_HEADWORD_REASON, ("headword",), headword in words),
            (HEADWORD_WITH_HOMONYM_REASON, ("headword",), bool(homonym)),
        )
        if redirect:
            found = (
                *shared,
                (
                    TARGET_WITH_HOMONYM_REASON,
                    (ENTRY_REFERENCES,),
                    bool(cells.get("target_homonym")),
                ),
            )
        else:
            filled = tuple(
                name for name in OPTIONAL_COLUMNS if cells.get(name)
            )
            years = all(cells.get(name) for name in YEAR_COLUMNS.values())
            found = (
                (OPTIONAL_FIELD_REASON, filled, bool(filled)),
                *shared,
                (MISSING_YEAR_REASON, (TAGS,), not years),
            )
        return next(
            ((reason, columns) for reason, columns, hit in found if hit),
            ("", ()),
        )

    def narrow(
        self, tables: Mapping[str, Sequence[tuple[str, ...]]]
    ) -> tuple[dict[str, list[tuple[str, ...]]], list[DeferredItem]]:
        """Split the long rows of a record into kept and deferred."""
        kept: dict[str, list[tuple[str, ...]]] = {}
        deferred: list[DeferredItem] = []
        for name, rows in tables.items():
            for cells in rows:
                if items := self._items(name, cells):
                    deferred.extend(items)
                else:
                    kept.setdefault(name, []).append(cells)
        return kept, deferred

    def _items(self, table: str, cells: tuple[str, ...]) -> list[DeferredItem]:
        """Return the deferred values of one row of a long table."""
        if table == REFERENCES_TABLE:
            level, target, homonym, sense = cells
            reason = (
                TARGET_WITH_HOMONYM_REASON
                if homonym
                else TARGET_WITH_SENSE_REASON
                if sense
                else ""
            )
            found = _Target(json.loads(target), homonym, sense)
            return _reference_items(level, found, reason) if reason else []
        if table == FORMS_TABLE and not cells[0]:
            return [
                DeferredItem(
                    "",
                    cells[1],
                    DEFINITION_FORM_REASON,
                    "attested_forms.form",
                )
            ]
        if table == VARIANTS_TABLE and cells[0] in self.variants:
            return [
                DeferredItem(
                    "",
                    cells[0],
                    REPEATED_VARIANT_REASON,
                    "variants.variant",
                )
            ]
        if table == EXAMPLES_TABLE:
            number, text, url = cells
            reason = (
                REPEATED_TEXT_REASON
                if text in self.texts
                else REPEATED_URL_REASON
                if url in self.urls
                else ""
                if url
                else MISSING_URL_REASON
            )
            return _example_items(number, text, url, reason) if reason else []
        return []


def uw_listed(
    rows: Iterable[
        tuple[
            bool,
            Mapping[str, str],
            Mapping[str, Sequence[tuple[str, ...]]],
        ]
    ],
) -> UwListed:
    """Find the repeats of ``(redirect, cells, long tables)`` rows."""
    headwords: tuple[list[str], list[str]] = [], []
    variants: list[str] = []
    texts: list[str] = []
    urls: list[str] = []
    for redirect, cells, tables in rows:
        headwords[redirect].append(split_homonym(_value(cells, "headword"))[0])
        variants.extend(row[0] for row in tables.get(VARIANTS_TABLE, ()))
        for _, text, url in tables.get(EXAMPLES_TABLE, ()):
            texts.append(text)
            urls.append(url)
    return UwListed(
        _repeated(headwords[False]),
        _repeated(headwords[True]),
        _repeated(variants),
        _repeated(texts),
        _repeated(urls),
    )
