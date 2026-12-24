"""One value per cell for the ``obserwatorium_uw`` tables."""

import json
import re
from collections import Counter
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import TYPE_CHECKING, Any, override

from polmorfex.core.io import json_text, read_tsv_batches_arrow, str_column
from polmorfex.pipeline.form_cleanup import resolve_dictionary_path

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping, Sequence
    from pathlib import Path

UW_SOURCE = "obserwatorium_uw"
UW_KEY = "uw_cleanup"
UW_REDIRECTS_PART = "redirects"

REFERENCES_TABLE = "references"
VARIANTS_TABLE = "variants"
UW_TABLE_COLUMNS: dict[str, tuple[str, ...]] = {
    REFERENCES_TABLE: (
        "record_row",
        "level",
        "target",
        "target_homonym",
        "target_sense",
        "label",
    ),
    VARIANTS_TABLE: ("record_row", "variant", "note"),
}
UW_JSON_COLUMNS = ("target", "label", "variant", "note")

ENTRY_LEVEL = "entry"
SENSE_LEVEL = "sense"
ENTRY_REFERENCES = "fields.Odsyłacze.text"
SENSE_REFERENCES = "senses.fields.Odsyłacze.text"
SENSE_VARIANTS = "senses.fields.Warianty.text"
INFORMATION = "fields.Informacje dodatkowe.text"
BACKGROUND = "fields.Informacje pozajęzykowe.text"
_MOVED_COLUMNS = (ENTRY_REFERENCES, SENSE_REFERENCES, SENSE_VARIANTS)
_REDIRECT_COLUMNS = {
    ENTRY_REFERENCES: ("target", "target_homonym", "target_sense"),
    INFORMATION: ("note",),
}

_HOMONYM = re.compile(r"^(.*?)(?: ([IVX]+))?$", re.DOTALL)
_ZERO_WIDTH = re.compile("[\u200b\ufeff\xad]")
_SPACE = re.compile(r"\s+")
_CROSS_REFERENCE = re.compile(r"\b(?:[Pp]or|[Zz]ob)\.")
_REFERENCE_CELL = re.compile(r"\s*(?:[Pp]or|[Zz]ob)\b")
_SENSE = re.compile(
    r"\(?\s*\bw\s+(?:(\d+)\.?\s*znaczeni\w*"
    r"|(?:zn\.?|znaczeniu)\s*(\d+))\.?\s*\)?"
)
_ENTRY_ID = re.compile(r"/hasla/(\d+)-2/")
_URL_TAIL = re.compile(r"[?#'].*$")
# A line this long that ends with a period is a sentence.
_LIST_WORDS = 4
_POINTER = re.compile(r"\s*[Zz]ob\.[\s,;.]*")


def split_homonym(headword: str) -> tuple[str, str]:
    """Split a final roman homonym number off ``headword``."""
    match = _HOMONYM.match(headword)
    return (match[1], match[2] or "") if match else (headword, "")


def _plain(text: str) -> str:
    """Drop zero-width characters and collapse white space."""
    return _SPACE.sub(" ", _ZERO_WIDTH.sub("", text)).strip()


def _url_key(url: str) -> str:
    """Return ``url`` without its query and final slash."""
    return _URL_TAIL.sub("", url).rstrip("/")


@dataclass(frozen=True, slots=True)
class UwIndex:
    """Every headword of Stage 00a, deferred ones included."""

    headwords: frozenset[str]
    by_id: dict[str, str]
    by_url: dict[str, str]
    with_separator: re.Pattern[str] | None

    def linked(self, href: str) -> str:
        """Return the headword a link leads to, or nothing."""
        if match := _ENTRY_ID.search(href):
            return self.by_id.get(match[1], "")
        return self.by_url.get(_url_key(href), "")


def uw_index(records: Iterable[Mapping[str, str]]) -> UwIndex:
    """Index the headwords of the Stage 00a cells of ``records``."""
    headwords: set[str] = set()
    by_id: dict[str, str] = {}
    by_url: dict[str, str] = {}
    for cells in records:
        values: dict[str, Any] = {
            name: json.loads(cells[name])
            for name in ("headword", "id", "url", "lookup_url")
            if cells.get(name)
        }
        if not (headword := _plain(str(values.get("headword") or ""))):
            continue
        headwords.add(headword)
        if "id" in values:
            by_id[str(values["id"])] = headword
        for name in ("url", "lookup_url"):
            if url := values.get(name):
                by_url[_url_key(str(url))] = headword
    joined = sorted(
        (word for word in headwords if "," in word or ";" in word),
        key=lambda word: (-len(word), word),
    )
    # A link may leave out the commas of the headword it names.
    patterns = [
        r"[,;]?\s*".join(map(re.escape, re.split(r"[,;]\s*", word)))
        for word in joined
    ]
    return UwIndex(
        frozenset(headwords),
        by_id,
        by_url,
        re.compile("|".join(patterns)) if patterns else None,
    )


class _Cell(HTMLParser):
    """The text of an HTML cell with the link of each character."""

    def __init__(self) -> None:
        super().__init__()
        self.text: list[str] = []
        self.links: list[str] = []
        self._href = ""

    @override
    def handle_starttag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        if tag == "a":
            self._href = dict(attrs).get("href") or ""
        elif tag in {"br", "p", "li", "div"}:
            self.handle_data("\n")

    @override
    def handle_endtag(self, tag: str) -> None:
        if tag == "a":
            self._href = ""

    @override
    def handle_data(self, data: str) -> None:
        data = _ZERO_WIDTH.sub("", data).replace("\xa0", " ")
        self.text.append(data)
        self.links.extend([self._href] * len(data))


def _cell_links(text: str, html: str) -> tuple[str, list[str]]:
    """Return the text of a cell and the link of each character."""
    parser = _Cell()
    if html:
        parser.feed(html)
        parser.close()
    else:
        parser.handle_data(text)
    return "".join(parser.text), parser.links


def _spans(
    text: str, index: UwIndex, kept: set[int]
) -> Iterator[tuple[int, int]]:
    """Split at commas and semicolons, except those ``kept``."""
    if index.with_separator:
        for match in index.with_separator.finditer(text):
            kept.update(range(*match.span()))
    start = 0
    for end, char in enumerate(f"{text};"):
        if char in ",;" and end not in kept:
            yield start, end
            start = end + 1


def _pieces(
    text: str, links: Sequence[str], index: UwIndex
) -> Iterator[tuple[str, str]]:
    """Yield the ``(piece, link)`` pairs of a list of references."""
    # ``por.`` and ``zob.`` separate too; keep the offsets.
    text = _CROSS_REFERENCE.sub(
        lambda m: m[0] if links[m.start()] else ";".ljust(len(m[0])), text
    )
    for start, end in _spans(text, index, set()):
        if piece := _plain(text[start:end]):
            found = Counter(
                link for link in links[start:end] if link
            ).most_common(1)
            yield piece, found[0][0] if found else ""


@dataclass(frozen=True, slots=True)
class _Target:
    """One referenced headword."""

    target: str
    homonym: str
    sense: str
    label: str

    def cells(self) -> tuple[str, str, str, str]:
        """Return the cells of the reference tables."""
        return (
            json_text(self.target),
            self.homonym,
            self.sense,
            json_text(self.label) if self.label else "",
        )


def _target(piece: str, link: str, index: UwIndex) -> _Target | None:
    """Resolve a piece by its text first, then by its link."""
    sense = ""
    if match := _SENSE.search(piece):
        sense = match[1] or match[2]
        piece = _plain(piece[: match.start()] + piece[match.end() :])
    piece = piece.strip(" ,;")
    if piece not in index.headwords:
        piece = piece.rstrip(" .")
    if not piece:
        return None
    found = piece
    if piece not in index.headwords and link:
        found = index.linked(link) or piece
    target, homonym = split_homonym(found)
    return _Target(target, homonym, sense, piece if piece != found else "")


def _is_sentence(text: str) -> bool:
    """Tell a sentence from a list of words."""
    return text.endswith(".") and len(text.split()) > _LIST_WORDS


def _references(text: str, html: str, index: UwIndex) -> list[_Target] | None:
    """Return the references of a cell, or ``None`` if it is prose."""
    plain, links = _cell_links(text, html)
    if (
        not any(links)
        and not _REFERENCE_CELL.match(plain)
        and _is_sentence(plain)
    ):
        return None
    return [
        target
        for piece, link in _pieces(plain, links, index)
        if (target := _target(piece, link, index))
    ]


def _pointer(text: str, html: str, index: UwIndex) -> list[_Target]:
    """Return the targets of a cell that only says ``zob. X``."""
    plain, links = _cell_links(text, html)
    loose = "".join(
        c for c, link in zip(plain, links, strict=True) if not link
    )
    if not any(links) or not _POINTER.fullmatch(loose):
        return []
    return _references(text, html, index) or []


def _redirect(text: str, html: str, index: UwIndex) -> _Target:
    """Return the only target of a redirect; never split it."""
    plain, links = _cell_links(text, html)
    piece = _plain(re.sub(r"^\s*[Zz]ob\.", "", plain))
    link = next(filter(None, links), "")
    if not (target := _target(piece, link, index)):
        msg = f"Redirect without a target: {text!r}"
        raise ValueError(msg)
    return target


def _parenthesized(text: str) -> set[int]:
    """Return the positions inside parentheses."""
    inside: set[int] = set()
    depth = 0
    for position, char in enumerate(text):
        depth += (char == "(") - (char == ")")
        if depth > 0:
            inside.add(position)
    return inside


def _variants(
    text: str, html: str, index: UwIndex
) -> Iterator[tuple[str, str]]:
    """Yield the ``(variant, note)`` cells of a variants cell."""
    plain, _ = _cell_links(text, html)
    for line in filter(None, map(_plain, plain.split("\n"))):
        # A sentence or a mislabeled reference is no variant.
        if _REFERENCE_CELL.match(line) or _is_sentence(line):
            yield "", json_text(line)
            continue
        for start, end in _spans(line, index, _parenthesized(line)):
            if piece := line[start:end].strip():
                yield json_text(piece), ""


def uw_columns(part: str, columns: Sequence[str]) -> list[str]:
    """Return the columns of a table after the cleanup."""
    if part != UW_REDIRECTS_PART:
        return [name for name in columns if name not in _MOVED_COLUMNS]
    return [
        new for name in columns for new in _REDIRECT_COLUMNS.get(name, (name,))
    ]


def _value(row: Mapping[str, str], column: str) -> str:
    """Return the decoded string of a JSON cell, else nothing."""
    cell = row.get(column, "")
    return str(json.loads(cell) or "") if cell else ""


def _cell(row: Mapping[str, str], column: str) -> tuple[str, str]:
    """Return the text and HTML of the field of a ``.text`` column."""
    html = column.removesuffix(".text") + ".html"
    return _value(row, column), _value(row, html)


def uw_redirect_row(row: Mapping[str, str], index: UwIndex) -> dict[str, str]:
    """Return the cells of a redirect with its resolved target."""
    target, homonym, sense, _ = _redirect(
        *_cell(row, ENTRY_REFERENCES), index
    ).cells()
    return {
        **row,
        "target": target,
        "target_homonym": homonym,
        "target_sense": sense,
        "note": row.get(INFORMATION, ""),
    }


def uw_record_row(
    row: Mapping[str, str], index: UwIndex
) -> tuple[dict[str, str], dict[str, list[tuple[str, ...]]]]:
    """Return the cells of a record and its rows of long tables."""
    cells = dict(row)
    tables: dict[str, list[tuple[str, ...]]] = {}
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
        tables.setdefault(REFERENCES_TABLE, []).extend(
            (level, *target.cells()) for target in targets
        )
    if targets := _pointer(*_cell(row, BACKGROUND), index):
        tables.setdefault(REFERENCES_TABLE, []).extend(
            (ENTRY_LEVEL, *target.cells()) for target in targets
        )
        cells[BACKGROUND] = ""
        cells[BACKGROUND.removesuffix(".text") + ".html"] = ""
    text, html = _cell(row, SENSE_VARIANTS)
    if text or html:
        tables[VARIANTS_TABLE] = list(_variants(text, html, index))
    return cells, tables


def uw_metadata(
    columns: Sequence[str], tables: Mapping[str, dict[str, Any]]
) -> dict[str, Any]:
    """Describe how to read a cleaned table back."""
    if "target" in columns:
        return {
            "restored_columns": list(_REDIRECT_COLUMNS),
            "replaced_columns": [
                name for names in _REDIRECT_COLUMNS.values() for name in names
            ],
        }
    for name, entry in tables.items():
        entry["columns"] = list(UW_TABLE_COLUMNS[name])
        entry["json_columns"] = [
            column
            for column in UW_TABLE_COLUMNS[name]
            if column in UW_JSON_COLUMNS
        ]
        entry["key_column"] = "record_row"
    return {"restored_columns": list(_MOVED_COLUMNS), "tables": dict(tables)}


def _decoded(column: str, cell: str) -> str:
    """Decode the cell of a long table."""
    return (
        str(json.loads(cell)) if cell and column in UW_JSON_COLUMNS else cell
    )


def _read_long(
    path: Path, columns: Sequence[str]
) -> dict[int, list[dict[str, str]]]:
    """Read a long table, grouped by its ``record_row``."""
    rows: dict[int, list[dict[str, str]]] = {}
    for batch in read_tsv_batches_arrow(path, list(columns)):
        for values in zip(
            *(str_column(batch, name) for name in columns), strict=True
        ):
            item = {
                name: _decoded(name, value)
                for name, value in zip(columns, values, strict=True)
            }
            rows.setdefault(int(item.pop("record_row")), []).append(item)
    return rows


class UwMerger:
    """Give the cells of a cleaned table back as lists of values."""

    def __init__(self, table_path: Path, summary: Mapping[str, Any]) -> None:
        """Load the long tables named by the summary."""
        meta: Mapping[str, Any] | None = summary.get(UW_KEY)
        self.active = meta is not None
        self._redirect = bool(meta and meta.get("replaced_columns"))
        self._tables = {
            name: _read_long(
                resolve_dictionary_path(
                    table_path, str(summary["path"]), str(entry["path"])
                ),
                UW_TABLE_COLUMNS[name],
            )
            for name, entry in (meta or {}).get("tables", {}).items()
        }

    def merge_into(self, row_num: int, cells: dict[str, str]) -> None:
        """Restore the cells of the 1-based ``row_num``."""
        if not self.active:
            return
        if self._redirect:
            target = {
                "target": _value(cells, "target"),
                "target_homonym": cells.pop("target_homonym", ""),
                "target_sense": cells.pop("target_sense", ""),
            }
            cells.pop("target", None)
            cells[ENTRY_REFERENCES] = json_text([target])
            cells[INFORMATION] = cells.pop("note", "")
            return
        references = self._tables.get(REFERENCES_TABLE, {}).get(row_num, [])
        for level, column in (
            (ENTRY_LEVEL, ENTRY_REFERENCES),
            (SENSE_LEVEL, SENSE_REFERENCES),
        ):
            items = [item for item in references if item["level"] == level]
            cells[column] = json_text(items) if items else ""
        variants = self._tables.get(VARIANTS_TABLE, {}).get(row_num, [])
        cells[SENSE_VARIANTS] = json_text(variants) if variants else ""
