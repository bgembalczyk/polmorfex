"""The closed lists of Kaikki rows which Stage 00b defers.

The user chose these conditions on 2026-12-25 and added some on
2026-12-26. They defer correct data too, such as
lemmas with their forms and senses with topics. A whole record keeps its
original cells, an element leaves its record active. The conditions of
related words and Polish links are in ``related_cleanup`` and
``pl_cleanup``.
"""

import json
from collections import Counter
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any

from polmorfex.core.io import json_text
from polmorfex.pipeline.etymology_cleanup import (
    ETYMOLOGY_NODE_COLUMNS,
    ETYMOLOGY_NODE_JSON_COLUMNS,
    GLOSSARY_LINKS,
    LINK_WITHOUT_LANGUAGE_REASON,
    clean_etymology_row,
    extract_etymology_links,
)
from polmorfex.pipeline.form_cleanup import (
    deduplicate_row_lists,
    filter_template_group,
)
from polmorfex.pipeline.kaikki_en_cleanup import (
    ALTERNATIVE_COLUMNS,
    ALTERNATIVES_TABLE,
    ETYMOLOGY_LONG_COLUMNS,
    ETYMOLOGY_TEMPLATES_TABLE,
    INFLECTED_PART,
    KAIKKI_EN_SOURCE,
    PARADIGM_PART,
    RECORDS_PART,
    link_reasons,
)
from polmorfex.pipeline.pl_cleanup import (
    clean_pl_forms_row,
    encode_pl_etymology_links,
    is_derived_text,
    split_malformed_etymology,
    split_malformed_forms,
    split_malformed_gloss,
    split_pl_links,
)
from polmorfex.pipeline.pl_cleanup.constants import MALFORMED_GLOSS_REASON
from polmorfex.pipeline.pl_compaction import (
    FORMS_RECIPE_COLUMN,
    GLOSS_LABEL_COLUMN,
    compact_pl_cells,
)
from polmorfex.pipeline.related_cleanup import extract_related_rows
from polmorfex.pipeline.sense_id import expand_row_values

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from polmorfex.pipeline.etymology_cleanup import (
        EtymologyLinkRow,
        EtymologyNode,
    )
    from polmorfex.pipeline.sense_id import SplitIdSpec
    from polmorfex.pipeline.singleton_lists import CompactSenseIndexSpec
    from polmorfex.pipeline.source_words.table_writers.row_checks import (
        RowChecks,
    )

KAIKKI_PL_SOURCE = "kaikki_plwiktionary"
KAIKKI_LISTED_SOURCES = (KAIKKI_EN_SOURCE, KAIKKI_PL_SOURCE)
DEFERRED_ELEMENTS_KEY = "deferred_elements"
LEMMA_WITH_FORMS_REASON = "lemma_with_forms"
LEMMA_WITH_FORM_OF_REASON = "lemma_with_form_of"
REPEATED_WORD_REASON = "repeated_word"
REPEATED_SENSE_HASH_REASON = "repeated_sense_hash"
LATER_SENSE_REASON = "later_sense"
SENSE_WITH_TOPICS_REASON = "sense_with_topics"
SENSE_WITH_TAGS_REASON = "sense_with_tags"
FORMS_WITH_RECIPE_REASON = "forms_with_recipe"
GLOSS_WITH_LABEL_REASON = "gloss_with_label"
MULTIPLE_ALTERNATIVES_REASON = "multiple_alternatives"
ALTERNATIVE_WITH_TAGS_REASON = "alternative_with_other_tags"
OTHER_LANGUAGE_TEMPLATE_REASON = "template_of_other_language"
TEMPLATE_THIRD_ARG_REASON = "template_with_third_arg"
MULTIPLE_NODES_REASON = "multiple_nodes"
REPEATED_TERM_REASON = "repeated_term"
TEMPLATE_NOT_ETY_REASON = "template_not_ety"
NESTED_NODE_REASON = "nested_node"
LINK_WITH_TARGET_PAGE_REASON = "link_with_target_page"
LINK_WITH_SENSE_REASON = "link_with_sense"
MULTIPLE_CATEGORIES_REASON = "multiple_categories"
MULTIPLE_TEMPLATES_REASON = "multiple_templates"
MULTIPLE_LINKS_REASON = "multiple_links"
REPEATED_DISPLAY_REASON = "repeated_display"
REPEATED_TEXT_REASON = "repeated_text"
TEMPLATE_SECOND_ARG_REASON = "template_with_second_arg"
NODE_WITHOUT_LANGUAGE_REASON = "node_without_language"
MISSING_GLOSS_REASON = "missing_gloss"
MISSING_FORMS_REASON = "missing_forms"
MISSING_TAGS_REASON = "missing_tags"
REPEATED_FORM_ENDINGS_REASON = "repeated_form_endings"

_PLAIN_ALTERNATIVE = json_text(["alternative"])
_POLISH_ARG = json_text("pl")
_ETY_NAME = "ety"
CATEGORY_TABLE = "records_categories"
# The categories of inflected forms; the split adds the part name.
INFLECTED_CATEGORY_TABLE = "categories"
NODE_TABLE = "etymology_nodes"

_DEFER = ("defer_reason", "defer_columns")
# Columns and JSON columns of the deferred element tables.
DEFERRED_ELEMENT_COLUMNS: dict[str, tuple[str, ...]] = {
    ALTERNATIVES_TABLE: ("inflected_row", *ALTERNATIVE_COLUMNS, *_DEFER),
    ETYMOLOGY_TEMPLATES_TABLE: (*ETYMOLOGY_LONG_COLUMNS, *_DEFER),
    NODE_TABLE: (*ETYMOLOGY_NODE_COLUMNS, *_DEFER),
    CATEGORY_TABLE: ("record_row", "category", *_DEFER),
    INFLECTED_CATEGORY_TABLE: ("inflected_row", "category", *_DEFER),
}
DEFERRED_ELEMENT_JSON_COLUMNS: dict[str, tuple[str, ...]] = {
    ALTERNATIVES_TABLE: ALTERNATIVE_COLUMNS,
    ETYMOLOGY_TEMPLATES_TABLE: ETYMOLOGY_LONG_COLUMNS[2:],
    NODE_TABLE: ETYMOLOGY_NODE_JSON_COLUMNS,
    CATEGORY_TABLE: ("category",),
    INFLECTED_CATEGORY_TABLE: ("category",),
}


@dataclass(frozen=True, slots=True)
class DeferredCells:
    """One element moved aside with its cells already written."""

    table: str
    cells: tuple[str, ...]
    reason: str
    column: str

    def to_cells(self, record_row: int) -> tuple[str, ...]:
        """Format this element as a TSV row of its deferred table."""
        return (str(record_row), *self.cells, self.reason, self.column)


def _filled(row: Mapping[str, str], column: str) -> bool:
    """Return whether the cell is neither empty nor JSON ``null``."""
    return row.get(column, "") not in {"", "null"}


def alternative_reason(
    cells: Sequence[tuple[str, str]], key_column: str
) -> tuple[str, str]:
    """Return ``(reason, column)`` of the form variants of one row."""
    if len(cells) > 1:
        return MULTIPLE_ALTERNATIVES_REASON, key_column
    if any(tags != _PLAIN_ALTERNATIVE for _, tags in cells):
        return ALTERNATIVE_WITH_TAGS_REASON, "tags"
    return "", ""


def template_reason(cells: tuple[str, ...]) -> tuple[str, str]:
    """Return ``(reason, column)`` of one long template row.

    ``cells`` are the index, name and three arguments.
    """
    _, _, language, _, third = cells
    if language != _POLISH_ARG:
        return OTHER_LANGUAGE_TEMPLATE_REASON, "args.1"
    if third not in {"", "null"}:
        return TEMPLATE_THIRD_ARG_REASON, "args.3"
    return "", ""


def template_reasons(
    templates: Sequence[tuple[str, ...]],
) -> list[tuple[str, str]]:
    """Return ``(reason, column)`` of each long row of one record.

    Only the rows without a reason of their own are counted, and the
    second argument is checked last.
    """
    found = [template_reason(cells) for cells in templates]
    many = sum(not reason for reason, _ in found) > 1
    out: list[tuple[str, str]] = []
    for cells, hit in zip(templates, found, strict=True):
        if hit[0]:
            out.append(hit)
        elif many:
            out.append((MULTIPLE_TEMPLATES_REASON, "record_row"))
        elif cells[3] not in {"", "null"}:
            out.append((TEMPLATE_SECOND_ARG_REASON, "args.2"))
        else:
            out.append(hit)
    return out


def node_reason(
    node: EtymologyNode, count: int, repeated_terms: set[str]
) -> tuple[str, str]:
    """Return ``(reason, column)`` of one of ``count`` nodes."""
    for reason, column, hit in (
        (MULTIPLE_NODES_REASON, "record_row", count > 1),
        (REPEATED_TERM_REASON, "term", node.term in repeated_terms),
        (
            TEMPLATE_NOT_ETY_REASON,
            "template_name",
            node.template_name != _ETY_NAME,
        ),
        (
            NESTED_NODE_REASON,
            "parent_node_id",
            node.parent_node_id is not None,
        ),
        (NODE_WITHOUT_LANGUAGE_REASON, "lang", not node.lang),
    ):
        if hit:
            return reason, column
    return "", ""


def link_deferrals(
    row: Mapping[str, str],
    links: Sequence[EtymologyLinkRow],
    source: str,
    *,
    listed: bool,
) -> list[str]:
    """Return why each link of one record defers, or ``""``.

    The conditions which compare links are not applied here.
    """
    named = [link for link in links if not link.without_language]
    reasons = (
        link_reasons(
            row,
            [link.display for link in named],
            GLOSSARY_LINKS.get(source, frozenset()),
        )
        if source == KAIKKI_EN_SOURCE
        else [""] * len(named)
    )
    found = dict(
        zip((link.link_index for link in named), reasons, strict=True)
    )
    out: list[str] = []
    for link in links:
        reason = found.get(link.link_index, LINK_WITHOUT_LANGUAGE_REASON)
        if not reason and listed:
            _, _, _, page, _, sense = link.to_cells(0)
            if page:
                reason = LINK_WITH_TARGET_PAGE_REASON
            elif sense:
                reason = LINK_WITH_SENSE_REASON
        out.append(reason)
    return out


def _endings(pattern: object) -> str:
    """Return the list of endings of a ``[cut, endings]`` cell."""
    return json_text(json.loads(str(pattern))[1])


@dataclass(slots=True)
class KaikkiListed:
    """What the listed conditions of one Kaikki source need.

    The sets hold the values which occur more than once in the tables
    as they are without these conditions.
    """

    source: str
    split_ids: dict[str, SplitIdSpec]
    dedup_groups: dict[str, tuple[str, ...]]
    sense_index: CompactSenseIndexSpec | None
    words: set[tuple[str, str]] = field(default_factory=set)
    hashes: set[tuple[str, str]] = field(default_factory=set)
    terms: set[str] = field(default_factory=set)
    phrases: set[str] = field(default_factory=set)
    displays: set[str] = field(default_factory=set)
    texts: set[str] = field(default_factory=set)
    # Lists of endings shared by different patterns of forms.
    endings: set[str] = field(default_factory=set)

    def narrow_links(
        self, links: Sequence[EtymologyLinkRow], reasons: list[str]
    ) -> list[str]:
        """Defer English links which are not alone and unique."""
        if self.source != KAIKKI_EN_SOURCE:
            return reasons
        many = reasons.count("") > 1
        return [
            reason
            or (MULTIPLE_LINKS_REASON if many else "")
            or (
                REPEATED_DISPLAY_REASON
                if link.display in self.displays
                else ""
            )
            for link, reason in zip(links, reasons, strict=True)
        ]

    def _hash(self, row: Mapping[str, str]) -> str:
        """Return the ``senses.id.hash`` cell of ``row``."""
        if "senses.id" not in self.split_ids:
            return ""
        return expand_row_values(("senses.id",), row, self.split_ids)[0]

    def _preview(self, row: Mapping[str, str]) -> dict[str, str]:
        """Return a Polish row with its forms and gloss cleaned."""
        cleaned, _ = clean_pl_forms_row(row)
        cleaned, _ = deduplicate_row_lists(
            cleaned,
            {
                group: columns
                for group, columns in self.dedup_groups.items()
                if set(columns) <= set(cleaned)
            },
        )
        cleaned, _ = split_malformed_forms(cleaned)
        cleaned, _ = split_malformed_gloss(cleaned)
        return cleaned

    def record_hit(
        self, part: str, row: Mapping[str, str]
    ) -> tuple[str, tuple[str, ...]]:
        """Return ``(reason, columns)`` if the whole record defers.

        ``row`` of the English source has the forms which are stored.
        """
        if self.source == KAIKKI_EN_SOURCE:
            return self._en_record_hit(part, row)
        reason, columns = self._pl_record_hit(row)
        if reason:
            return reason, columns
        return self._pl_gap_hit(row)

    def _en_record_hit(
        self, part: str, row: Mapping[str, str]
    ) -> tuple[str, tuple[str, ...]]:
        """Check one row of one of the three English tables."""
        if part == RECORDS_PART:
            reason, columns = self._lemma_hit(row)
            if reason:
                return reason, columns
        if part != PARADIGM_PART and (part, row.get("word", "")) in self.words:
            return REPEATED_WORD_REASON, ("word",)
        if (part, self._hash(row)) in self.hashes:
            return REPEATED_SENSE_HASH_REASON, ("senses.id.hash",)
        return "", ()

    @staticmethod
    def _lemma_hit(row: Mapping[str, str]) -> tuple[str, tuple[str, ...]]:
        """Return why an English lemma row has forms of its own."""
        forms = tuple(
            column
            for column in ("forms.form", "forms.tags")
            if _filled(row, column)
        )
        if forms:
            return LEMMA_WITH_FORMS_REASON, forms
        if _filled(row, "senses.form_of.word"):
            return LEMMA_WITH_FORM_OF_REASON, ("senses.form_of.word",)
        return "", ()

    def _pl_record_hit(
        self, row: Mapping[str, str]
    ) -> tuple[str, tuple[str, ...]]:
        """Check one Polish record as its cells would be written."""
        index = self.sense_index
        if index and index.compact_cell(row.get(index.column, "")) not in {
            "",
            "null",
        }:
            return LATER_SENSE_REASON, (index.column,)
        for column, reason in (
            ("senses.topics", SENSE_WITH_TOPICS_REASON),
            ("senses.tags", SENSE_WITH_TAGS_REASON),
        ):
            if _filled(row, column):
                return reason, (column,)
        preview = self._pl_cells(row)
        for column, reason in (
            (FORMS_RECIPE_COLUMN, FORMS_WITH_RECIPE_REASON),
            (GLOSS_LABEL_COLUMN, GLOSS_WITH_LABEL_REASON),
        ):
            if preview[column]:
                return reason, (column,)
        return "", ()

    def _pl_cells(self, row: Mapping[str, str]) -> dict[str, str]:
        """Return a Polish row with the cells which would be written."""
        preview = self._preview(row)
        compact_pl_cells(preview)
        return preview

    def _pl_gap_hit(
        self, row: Mapping[str, str]
    ) -> tuple[str, tuple[str, ...]]:
        """Check a Polish record which the other conditions keep."""
        cells = self._pl_cells(row)
        if cells.get("senses.glosses", "") in {"", "null", "[]"}:
            broken = split_malformed_gloss(row)[1]
            reason = MALFORMED_GLOSS_REASON if broken else MISSING_GLOSS_REASON
            return reason, ("senses.glosses",)
        if empty := tuple(
            column
            for column in ("forms.form", "forms.tags")
            if not cells.get(column)
        ):
            return MISSING_FORMS_REASON, empty
        if not cells.get("tags"):
            return MISSING_TAGS_REASON, ("tags",)
        if _endings(cells["forms.form"]) in self.endings:
            return REPEATED_FORM_ENDINGS_REASON, ("forms.form",)
        return "", ()

    def _values(
        self,
        part: str,
        row: Mapping[str, str],
        nodes: Sequence[EtymologyNode],
        checks: RowChecks,
    ) -> Iterable[tuple[str, object]]:
        """Yield the values of ``row`` which must not repeat."""
        if self.source == KAIKKI_PL_SOURCE:
            split = extract_related_rows(self._preview(row))
            yield from (("phrases", p.word) for p in split.phrases)
            # Only the records which stay are compared, as they are
            # without the conditions on what they lack.
            stored = checks.stored_forms(dict(row))
            if self._pl_record_hit(stored)[0]:
                return
            if pattern := self._pl_cells(stored).get("forms.form"):
                yield "patterns", pattern
            if checks.layout.clean_pl_etymology and (
                text := self._etymology_text(row)
            ):
                yield "texts", text
            return
        if part != PARADIGM_PART:
            yield "words", (part, row.get("word", ""))
        if part in {INFLECTED_PART, PARADIGM_PART}:
            yield "hashes", (part, self._hash(row))
        yield from (("terms", node.term) for node in nodes if node.term)

    def _displays(self, row: dict[str, str], checks: RowChecks) -> list[str]:
        """Return the displays of the links which would be written."""
        if not (
            checks.layout.clean_etymology
            and checks.layout.part_has_col(RECORDS_PART, "etymology_links")
        ):
            return []
        for rule in checks.template_filters:
            row, _ = filter_template_group(row, rule)
        row, _, _ = clean_etymology_row(row)
        if columns := self.dedup_groups.get("etymology_links"):
            row, _ = deduplicate_row_lists(row, {"etymology_links": columns})
        links = extract_etymology_links(row.get("etymology_links", ""))
        reasons = link_deferrals(row, links, self.source, listed=True)
        return [
            link.display
            for link, reason in zip(links, reasons, strict=True)
            if not reason
        ]

    def _etymology_text(self, row: Mapping[str, str]) -> str:
        """Return the text ``etymology.tsv`` would hold for ``row``."""
        row = self._preview(row)
        headword = str(json.loads(row.get("word", "") or '""'))
        links, _ = split_pl_links(
            row.get("etymology_links", ""), headword, listed=True
        )
        text, _ = split_malformed_etymology(row.get("etymology_texts", ""))
        derived = is_derived_text(text, encode_pl_etymology_links(links))
        return "" if derived or text == "null" else text

    def count(
        self, rows: Iterable[dict[str, str]], checks: RowChecks
    ) -> KaikkiListed:
        """Find the repeated values of one table before it is written.

        ``checks`` must not apply these conditions yet, so that the
        rows go through the other ones and the split of the tables.
        """
        checks = replace(checks, mapped_values={})
        seen: dict[str, Counter[object]] = {
            name: Counter()
            for name in (
                "words",
                "hashes",
                "terms",
                "phrases",
                "displays",
                "texts",
                "patterns",
            )
        }
        # Word, hash and link displays of the English lemma rows. The
        # repeated words must be known before the rest is counted.
        lemmas: list[tuple[str, str, list[str]]] = []
        for row in rows:
            processed, _, hits = checks.prepare_row(row)
            if hits:
                continue
            nodes, _, hits = checks.check_post_prepare_deferral(
                RECORDS_PART, processed
            )
            if hits:
                continue
            split = checks.layout.matching_split(processed)
            part = split.table_name if split else RECORDS_PART
            if not checks.layout.part_has_col(
                part, "etymology_templates.name"
            ):
                nodes = ()
            for name, value in self._values(part, processed, nodes, checks):
                seen[name][value] += 1
            if (
                self.source == KAIKKI_EN_SOURCE
                and part == RECORDS_PART
                and not self._lemma_hit(checks.stored_forms(processed))[0]
            ):
                lemmas.append(
                    (
                        processed.get("word", ""),
                        self._hash(processed),
                        self._displays(processed, checks),
                    )
                )
        for word, sense_hash, displays in lemmas:
            if seen["words"][RECORDS_PART, word] > 1:
                continue
            if sense_hash:
                seen["hashes"][RECORDS_PART, sense_hash] += 1
            seen["displays"].update(displays)
        # A pattern counts once, however many records use it.
        seen["endings"] = Counter(map(_endings, seen.pop("patterns")))
        repeated: dict[str, Any] = {
            name: {value for value, count in counts.items() if count > 1}
            for name, counts in seen.items()
        }
        return replace(self, **repeated)
