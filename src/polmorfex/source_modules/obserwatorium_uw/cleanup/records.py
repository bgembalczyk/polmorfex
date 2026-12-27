"""Row builders and column helpers for the UW sidecar tables."""

import json
from typing import TYPE_CHECKING

from polmorfex.core.io import json_text
from polmorfex.pipeline.item_deferral import DeferredItem
from polmorfex.pipeline.singleton_lists.constants import (
    MISSING_REQUIRED_REASON,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from polmorfex.source_modules.obserwatorium_uw.cleanup.index import UwIndex


from polmorfex.source_modules.obserwatorium_uw.cleanup.constants import (
    _MOVED_COLUMNS,
    _REDIRECT_COLUMNS,
    _REMOVED_COMMENT,
    _REWRITTEN,
    _WEB_ADDRESS,
    BACKGROUND,
    DUPLICATE_RECORD_REASON,
    ENTRY_LEVEL,
    ENTRY_REFERENCES,
    EXAMPLES_TABLE,
    FORMS_TABLE,
    INFORMATION,
    MALFORMED_URL_REASON,
    MISLABELED_EXAMPLES,
    REFERENCES_TABLE,
    REMOVED_COMMENT_REASON,
    SELF_REFERENCE_REASON,
    SENSE_DEFINITION,
    SENSE_EXAMPLES,
    SENSE_LEVEL,
    SENSE_REFERENCES,
    SENSE_VARIANTS,
    SPARSE_VALUE_REASON,
    TAGS,
    UNKNOWN_TARGET_REASON,
    UW_REDIRECTS_PART,
    VARIANTS_TABLE,
    YEAR_COLUMNS,
)
from polmorfex.source_modules.obserwatorium_uw.cleanup.forms import (
    _forms,
    form_defect,
)
from polmorfex.source_modules.obserwatorium_uw.cleanup.html_cells import (
    _Example,
    _examples,
    _parse,
    _source_cuts,
)
from polmorfex.source_modules.obserwatorium_uw.cleanup.references import (
    _pointer,
    _redirect,
    _references,
    _Target,
    _variants,
)
from polmorfex.source_modules.obserwatorium_uw.cleanup.text import (
    _plain,
    _value,
    split_homonym,
)


def uw_columns(part: str, columns: Sequence[str]) -> list[str]:
    """Return the columns of a table after the cleanup.

    The HTML stays in stage 00a; the tables keep what it said.
    """
    redirect = part == UW_REDIRECTS_PART
    replaced = (
        {**_REDIRECT_COLUMNS, INFORMATION: ()}
        if redirect
        else {TAGS: (TAGS, *YEAR_COLUMNS.values())}
    )
    return [
        new
        for name in columns
        if not name.endswith(".html")
        and (redirect or name not in _MOVED_COLUMNS)
        for new in replaced.get(name, (name,))
    ]


def _split_years(cells: dict[str, str]) -> None:
    """Move the year tags of ``cells`` into columns of their own."""
    cell = cells.get(TAGS, "")
    labels: list[str] = []
    cells.update(dict.fromkeys(YEAR_COLUMNS.values(), ""))
    for label in json.loads(cell) if cell else ():
        for prefix, column in YEAR_COLUMNS.items():
            year = str(label).removeprefix(prefix)
            if year != label and year.isdecimal():
                if cells[column]:
                    msg = f"Two {column} tags in {cell}"
                    raise ValueError(msg)
                cells[column] = year
                break
        else:
            labels.append(label)
    if cell:
        cells[TAGS] = json_text(labels)


def _drop_notice(cells: dict[str, str]) -> None:
    """Remove the notice of the failure of the site."""
    information = _value(cells, INFORMATION)
    if not _REWRITTEN.search(information):
        return
    rest = _REWRITTEN.sub("", information).strip()
    cells[INFORMATION] = json_text(rest) if rest else ""


def _cell(row: Mapping[str, str], column: str) -> tuple[str, str]:
    """Return the text and HTML of the field of a ``.text`` column."""
    html = column.removesuffix(".text") + ".html"
    return _value(row, column), _value(row, html)


def uw_deferral(
    row: Mapping[str, str], index: UwIndex, *, redirect: bool
) -> tuple[str, tuple[str, ...]]:
    """Return why a whole row is deferred, and the columns at fault."""
    if redirect:
        target = _redirect(*_cell(row, ENTRY_REFERENCES), index)
        if not index.knows(target.target, target.homonym):
            return UNKNOWN_TARGET_REASON, (ENTRY_REFERENCES,)
    elif _plain(_value(row, "headword")) in index.duplicates:
        return DUPLICATE_RECORD_REASON, ("headword",)
    elif not _value(row, SENSE_DEFINITION):
        return MISSING_REQUIRED_REASON, (SENSE_DEFINITION,)
    return "", ()


def uw_redirect_row(
    row: Mapping[str, str], index: UwIndex
) -> tuple[dict[str, str], list[DeferredItem]]:
    """Return the cells of a redirect and its broken values."""
    cells = dict(row)
    _split_years(cells)
    _drop_notice(cells)
    target = _redirect(*_cell(row, ENTRY_REFERENCES), index)
    sparse = {
        "target_sense": target.sense,
        "note": cells.pop(INFORMATION, ""),
        **{name: cells.pop(name) for name in YEAR_COLUMNS.values()},
    }
    cells.update(
        target=json_text(target.target), target_homonym=target.homonym
    )
    return cells, [
        DeferredItem("", value, SPARSE_VALUE_REASON, f"redirects.{name}")
        for name, value in sparse.items()
        if value
    ]


def uw_record_row(
    row: Mapping[str, str], index: UwIndex
) -> tuple[
    dict[str, str], dict[str, list[tuple[str, ...]]], list[DeferredItem]
]:
    """Return a record, its long tables and its broken values."""
    cells = dict(row)
    deferred: list[DeferredItem] = []
    _split_years(cells)
    _drop_notice(cells)
    tables: dict[str, list[tuple[str, ...]]] = {}
    references: list[tuple[str, _Target]] = []
    for level, column in (
        (ENTRY_LEVEL, ENTRY_REFERENCES),
        (SENSE_LEVEL, SENSE_REFERENCES),
    ):
        text, html = _cell(row, column)
        if not text and not html:
            continue
        targets = _references(text, html, index)
        if targets is None:
            information = _value(cells, INFORMATION)
            cells[INFORMATION] = json_text(
                "\n".join(filter(None, (information, text)))
            )
            continue
        references.extend((level, target) for target in targets)
    if targets := _pointer(*_cell(row, BACKGROUND), index):
        references.extend((ENTRY_LEVEL, target) for target in targets)
        cells[BACKGROUND] = ""
    headword = _plain(_value(row, "headword"))
    _add_references(references, headword, index, tables, deferred)
    _add_variants_and_examples(row, index, tables, deferred)
    return cells, tables, deferred


def _add_references(
    references: Iterable[tuple[str, _Target]],
    headword: str,
    index: UwIndex,
    tables: dict[str, list[tuple[str, ...]]],
    deferred: list[DeferredItem],
) -> None:
    """Add each target once, unless it leads nowhere else."""
    own = split_homonym(headword)
    seen: set[_Target] = set()
    for level, target in references:
        if target in seen:
            continue
        seen.add(target)
        if (target.target, target.homonym) == own:
            reason = SELF_REFERENCE_REASON
        elif not index.knows(target.target, target.homonym):
            reason = UNKNOWN_TARGET_REASON
        else:
            tables.setdefault(REFERENCES_TABLE, []).append(
                (level, *target.cells())
            )
            continue
        deferred.extend(_reference_items(level, target, reason))


def _reference_items(
    level: str, target: _Target, reason: str
) -> list[DeferredItem]:
    """Return the deferred values of one reference."""
    name = " ".join(filter(None, (target.target, target.homonym)))
    return [
        DeferredItem(level, value, reason, f"references.{column}")
        for column, value in (
            ("target", json_text(name)),
            ("target_sense", target.sense),
        )
        if value
    ]


def _example_items(
    number: str, text: str, url: str, reason: str
) -> list[DeferredItem]:
    """Return the deferred values of one example."""
    return [
        DeferredItem(number, value, reason, column)
        for column, value in (
            ("examples.text", text),
            ("examples.source_url", url),
        )
        if value
    ]


def _example_row(
    number: str, example: _Example, deferred: list[DeferredItem]
) -> tuple[str, str, str] | None:
    """Return the row of an example without its broken values."""
    text = json_text(example.text)
    url = json_text(example.url) if example.url else ""
    if _REMOVED_COMMENT.fullmatch(example.text):
        deferred.extend(
            _example_items(number, text, url, REMOVED_COMMENT_REASON)
        )
        return None
    if url and not _WEB_ADDRESS.fullmatch(example.url):
        deferred.append(
            DeferredItem(
                number, url, MALFORMED_URL_REASON, "examples.source_url"
            )
        )
        url = ""
    return number, text, url


def _add_variants_and_examples(
    row: Mapping[str, str],
    index: UwIndex,
    tables: dict[str, list[tuple[str, ...]]],
    deferred: list[DeferredItem],
) -> None:
    """Add the long tables of variants, examples and bold forms."""
    text, html = _cell(row, SENSE_VARIANTS)
    examples_text, examples_html = _cell(row, SENSE_EXAMPLES)
    if (headword := _value(row, "headword")) in MISLABELED_EXAMPLES:
        mislabeled = _parse(text, html)
        if examples_text or not any(_source_cuts(mislabeled)):
            msg = f"The examples of {headword!r} moved in the source"
            raise ValueError(msg)
        examples_text, examples_html = text, html
    elif text or html:
        tables[VARIANTS_TABLE] = [
            (variant,) for variant in _variants(text, html, index)
        ]
    definition = _parse(*_cell(row, SENSE_DEFINITION))
    # A definition has no example index.
    forms = [
        ("", form) for form in _forms(definition, 0, len(definition.text) + 1)
    ]
    cell = _parse(examples_text, examples_html)
    for number, example in enumerate(_examples(cell), start=1):
        if kept := _example_row(str(number), example, deferred):
            tables.setdefault(EXAMPLES_TABLE, []).append(kept)
        forms.extend(
            (str(number), form)
            for form in _forms(cell, example.start, example.end)
        )
    _add_forms(forms, split_homonym(_plain(headword))[0], tables, deferred)


def _add_forms(
    forms: Iterable[tuple[str, str]],
    headword: str,
    tables: dict[str, list[tuple[str, ...]]],
    deferred: list[DeferredItem],
) -> None:
    """Add the bold forms which can be forms of ``headword``."""
    for number, form in forms:
        cell = json_text(form)
        if reason := form_defect(form, headword):
            deferred.append(
                DeferredItem(number, cell, reason, "attested_forms.form")
            )
        else:
            tables.setdefault(FORMS_TABLE, []).append((number, cell))
