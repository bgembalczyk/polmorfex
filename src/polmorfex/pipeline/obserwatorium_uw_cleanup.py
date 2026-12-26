"""One value per cell for the ``obserwatorium_uw`` tables."""

import json
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import TYPE_CHECKING, Any, override

from polmorfex.core.io import json_text, read_tsv_batches_arrow, str_column
from polmorfex.pipeline.constants import DROPPED_COLUMNS_KEY
from polmorfex.pipeline.form_cleanup import resolve_dictionary_path
from polmorfex.pipeline.item_deferral import DeferredItem
from polmorfex.pipeline.singleton_lists.constants import (
    MISSING_REQUIRED_REASON,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping, Sequence
    from pathlib import Path

UW_SOURCE = "obserwatorium_uw"
UW_KEY = "uw_cleanup"
UW_REDIRECTS_PART = "redirects"

REFERENCES_TABLE = "references"
VARIANTS_TABLE = "variants"
EXAMPLES_TABLE = "examples"
FORMS_TABLE = "attested_forms"
UW_TABLE_COLUMNS: dict[str, tuple[str, ...]] = {
    REFERENCES_TABLE: (
        "record_row",
        "level",
        "target",
        "target_homonym",
        "target_sense",
    ),
    VARIANTS_TABLE: ("record_row", "variant"),
    EXAMPLES_TABLE: ("record_row", "example_index", "text", "source_url"),
    FORMS_TABLE: ("record_row", "example_index", "form"),
}
UW_JSON_COLUMNS = (
    "target",
    "variant",
    "text",
    "source_url",
    "form",
)
# Their examples stand under the label of the variants.
MISLABELED_EXAMPLES = frozenset({"patourbanistyka", "spornoseksualizm"})

ENTRY_LEVEL = "entry"
SENSE_LEVEL = "sense"
ENTRY_REFERENCES = "fields.Odsyłacze.text"
SENSE_REFERENCES = "senses.fields.Odsyłacze.text"
SENSE_VARIANTS = "senses.fields.Warianty.text"
SENSE_EXAMPLES = "senses.fields.Przykłady użycia.text"
SENSE_DEFINITION = "senses.fields.Definicja.text"
TAGS = "tags.label"
YEAR_COLUMNS = {
    "Zarejestrowane w ": "registered_year",
    "Opracowane w ": "developed_year",
}
# A notice of the site about its own failure, not about the word.
_REWRITTEN = re.compile(
    r"Hasło\s+zostało\s+opracowane\s+ponownie\s+w\s+2026\s+r\.\s+"
    r"Wcześniejsza\s+wersja\s+hasła\s+została\s+utracona\s+w\s+2025\s+r\.\s+"
    r"wskutek\s+awarii\s+witryny\s+OJ\s+UW\."
)
INFORMATION = "fields.Informacje dodatkowe.text"
BACKGROUND = "fields.Informacje pozajęzykowe.text"
# A record with any of these fields is deferred.
OPTIONAL_COLUMNS = (
    INFORMATION,
    "fields.Informacja o pochodzeniu jednostki.text",
    BACKGROUND,
    "fields.Informacja o rodzimości/obcości jednostki.text",
    "fields.Informacja słowotwórcza.text",
)
_MOVED_COLUMNS = (
    ENTRY_REFERENCES,
    SENSE_REFERENCES,
    SENSE_VARIANTS,
    SENSE_EXAMPLES,
)
_REDIRECT_COLUMNS = {ENTRY_REFERENCES: ("target", "target_homonym")}

HOMONYM = re.compile(r"^(.*?)(?: ([IVX]+))?$", re.DOTALL)
_ZERO_WIDTH = re.compile("[\u200b\ufeff\xad]")
_SPACE = re.compile(r"\s+")
_CROSS_REFERENCE = re.compile(r"\b(?:[Pp]or|[Zz]ob)\.")
_REFERENCE_CELL = re.compile(r"\s*(?:[Pp]or|[Zz]ob)\b")
_SENSE = re.compile(
    r"\(?\s*\bw\s+(?:(\d+)\.?\s*znaczeni\w*"
    r"|(?:zn\.?|znaczeniu)\s*(\d+))\.?\s*\)?"
)
_ENTRY_ID = re.compile(r"/hasla/(\d+)-2/")
# A link or a note that only names the source of an example.
_SOURCE = re.compile(
    r"\s*\(?\s*[źżz]r[óo]d[łl][o0]\s*\)?[.,;]?\s*", re.IGNORECASE
)
# A time in a recording may stand before the closing bracket.
_AFTER_SOURCE = re.compile(
    r"(?:,[^\S\n]*\d{1,2}:\d{2}(?=[^\S\n]*[)\]]))?[^\S\n]*[)\]]?[.,;]*"
)
# A bracketed source without a link ends an example at its line end.
_PLAIN_SOURCE = re.compile(
    r"(?:\(?\[[^\[\]]{1,200}\]\)?|\([^()]{1,200}\))[.;]?(?=[^\S\n]*\n\s*\S)"
)
_SOURCE_WORD = re.compile(
    r"facebook|https?:|dostęp|zasł|rozmowa|post prywatny", re.IGNORECASE
)
_SPACES = re.compile("[ \xa0]+")
_WEB_ADDRESS = re.compile(r"https?://[^\s/]+\.\S+")
_REMOVED_COMMENT = re.compile(r"\[komentarz usunięty[^\]]*\]")
MALFORMED_URL_REASON = "malformed_url"
REMOVED_COMMENT_REASON = "removed_comment"
FORM_FRAGMENT_REASON = "form_fragment"
UNRELATED_FORM_REASON = "unrelated_form"
PHRASE_NOT_FORM_REASON = "phrase_not_form"
MALFORMED_FORM_REASON = "malformed_form"
SELF_REFERENCE_REASON = "self_reference"
UNKNOWN_TARGET_REASON = "unknown_target"
DUPLICATE_RECORD_REASON = "duplicate_record"
# Too few redirects have these to keep a column.
SPARSE_VALUE_REASON = "sparse_value"
# Listed by the user on 2026-12-26; they defer correct data too.
OPTIONAL_FIELD_REASON = "optional_field"
REPEATED_HEADWORD_REASON = "repeated_headword"
HEADWORD_WITH_HOMONYM_REASON = "headword_with_homonym"
MISSING_YEAR_REASON = "missing_year"
TARGET_WITH_HOMONYM_REASON = "target_with_homonym"
TARGET_WITH_SENSE_REASON = "target_with_sense"
REPEATED_VARIANT_REASON = "repeated_variant"
REPEATED_TEXT_REASON = "repeated_text"
REPEATED_URL_REASON = "repeated_source_url"
MISSING_URL_REASON = "missing_source_url"
DEFINITION_FORM_REASON = "form_from_definition"
_WORD = re.compile(r"\w+")
_DOUBLE_QUOTES = re.compile('["\u201c\u201d\u201e]')
# A form this much shorter than a phrase is only a part of it.
_FRAGMENT_SHARE = 0.75
_EXTRA_WORDS = 5
_BEFORE_SOURCE = re.compile(r"[(\[]\s*$")
# A source that was written without its link.
_UNLINKED_SOURCE = re.compile(r"\(\s*[źżz]r[óo]d[łl][o0]\s*\)", re.IGNORECASE)
_LINE_BREAK = re.compile(r"[^\S\n\xa0]*\n\s*")
# Punctuation and quotes around a bold form.
_EDGE = (
    " \t\r\n\xa0.,;:!?\"'()[]{}<>-*/|"
    "\u2013\u2014\u2026\u00ab\u00bb\u2018\u2019\u201a\u201c\u201d\u201e"
)
# What closes a bracket or a quote, and what may have opened it.
_OPENERS = {
    ")": "(",
    "]": "[",
    "}": "{",
    '"': '"',
    "\u00bb": "\u00ab",
    "\u2019": "\u201a\u2018",
    "\u201d": "\u201e\u201c",
    "\u201c": "\u201e",
}
_URL_TAIL = re.compile(r"[?#'].*$")
# A line this long that ends with a period is a sentence.
_LIST_WORDS = 4
_POINTER = re.compile(r"\s*[Zz]ob\.[\s,;.]*")


def split_homonym(headword: str) -> tuple[str, str]:
    """Split a final roman homonym number off ``headword``."""
    match = HOMONYM.match(headword)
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
    # Headwords without their homonym numbers.
    titles: frozenset[str]
    # Capitalized copies of another headword with the same examples.
    duplicates: frozenset[str]

    def knows(self, target: str, homonym: str) -> bool:
        """Tell whether a headword is the target of a reference."""
        if homonym:
            return f"{target} {homonym}" in self.headwords
        return target in self.titles

    def linked(self, href: str) -> str:
        """Return the headword a link leads to, or nothing."""
        if match := _ENTRY_ID.search(href):
            return self.by_id.get(match[1], "")
        return self.by_url.get(_url_key(href), "")


def _sense_examples(cells: Mapping[str, str]) -> str:
    """Return the example texts of the Stage 00a senses."""
    return "\n".join(
        _plain(field["text"])
        for sense in json.loads(cells.get("senses") or "[]")
        for field in sense.get("fields", ())
        if field["label"] == "Przykłady użycia" and field.get("text")
    )


def uw_index(records: Iterable[Mapping[str, str]]) -> UwIndex:
    """Index the headwords of the Stage 00a cells of ``records``."""
    headwords: set[str] = set()
    by_id: dict[str, str] = {}
    by_url: dict[str, str] = {}
    # Spellings of one word which share their examples.
    spellings: dict[tuple[str, str], set[str]] = {}
    for cells in records:
        values: dict[str, Any] = {
            name: json.loads(cells[name])
            for name in ("headword", "id", "url", "lookup_url")
            if cells.get(name)
        }
        if not (headword := _plain(str(values.get("headword") or ""))):
            continue
        headwords.add(headword)
        if examples := _sense_examples(cells):
            key = headword.casefold(), examples
            spellings.setdefault(key, set()).add(headword)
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
        frozenset(split_homonym(word)[0] for word in headwords),
        frozenset(
            word
            for words in spellings.values()
            if any(word == word.lower() for word in words)
            for word in words
            if word != word.lower()
        ),
    )


class _Cell(HTMLParser):
    """The text of an HTML cell and the ranges of its elements."""

    def __init__(self) -> None:
        super().__init__()
        self.text = ""
        # ``(start, end, href)`` of each link and source note.
        self.anchors: list[tuple[int, int, str]] = []
        self.notes: list[tuple[int, int]] = []
        self.bold: list[tuple[int, int]] = []
        self._anchor: tuple[int, str] | None = None
        self._spans: list[int | None] = []
        self._bold_depth = 0
        self._bold_start = 0

    @override
    def handle_starttag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        if tag == "a":
            self._anchor = (len(self.text), dict(attrs).get("href") or "")
        elif tag == "span":
            source = dict(attrs).get("class") == "source"
            self._spans.append(len(self.text) if source else None)
        elif tag in {"strong", "b"}:
            if not self._bold_depth:
                self._bold_start = len(self.text)
            self._bold_depth += 1
        elif tag in {"br", "p", "li", "div"}:
            self.handle_data("\n")

    @override
    def handle_endtag(self, tag: str) -> None:
        end = len(self.text)
        if tag == "a" and self._anchor:
            self.anchors.append((self._anchor[0], end, self._anchor[1]))
            self._anchor = None
        elif tag == "span" and self._spans:
            if (start := self._spans.pop()) is not None:
                self.notes.append((start, end))
        elif tag in {"strong", "b"} and self._bold_depth:
            self._bold_depth -= 1
            if self._bold_depth or end == self._bold_start:
                return
            # Bold parts that touch are one word cut in two.
            if self.bold and self.bold[-1][1] == self._bold_start:
                self.bold[-1] = (self.bold[-1][0], end)
            else:
                self.bold.append((self._bold_start, end))

    @override
    def handle_data(self, data: str) -> None:
        self.text += _ZERO_WIDTH.sub("", data)


def _parse(text: str, html: str) -> _Cell:
    """Parse the HTML of a cell, or take its text if it has none."""
    parser = _Cell()
    if html:
        # Line breaks of the HTML source are only white space.
        parser.feed(re.sub(r"[\r\n]+", " ", html))
        parser.close()
    else:
        parser.handle_data(text.replace("\r", ""))
    return parser


def _cell_links(text: str, html: str) -> tuple[str, list[str]]:
    """Return the text of a cell and the link of each character."""
    cell = _parse(text, html)
    links = [""] * len(cell.text)
    for start, end, href in cell.anchors:
        links[start:end] = [href] * (end - start)
    return cell.text.replace("\xa0", " "), links


@dataclass(frozen=True, slots=True)
class _Example:
    """One example, the range of the cell it spans and its source."""

    start: int
    end: int
    text: str
    url: str


def _source_cuts(cell: _Cell) -> Iterator[tuple[int, int, str | None]]:
    """Yield where examples end: ``(start, end, url)``.

    The ``url`` of a note that stays in the text is ``None``.
    """
    for start, end, href in cell.anchors:
        if _SOURCE.fullmatch(cell.text[start:end]):
            yield start, end, href
    for match in _UNLINKED_SOURCE.finditer(cell.text):
        inside = any(
            start < match.end() and match.start() < end
            for start, end, _ in (
                *cell.anchors,
                *((*n, "") for n in cell.notes),
            )
        )
        if not inside:
            yield *match.span(), ""
    for match in _PLAIN_SOURCE.finditer(cell.text):
        if _SOURCE_WORD.search(match[0]):
            yield match.end(), match.end(), None
    for start, end in cell.notes:
        if _SOURCE.fullmatch(cell.text[start:end]):
            yield start, end, ""
        else:
            tail = _AFTER_SOURCE.match(cell.text, end)
            cut = tail.end() if tail else end
            yield cut, cut, None


def _examples(cell: _Cell) -> Iterator[_Example]:
    """Split the examples of a cell after each of their sources."""
    position = 0
    follows = False
    cuts = [*sorted(_source_cuts(cell), key=lambda cut: cut[:2])]
    for start, end, url in [*cuts, (len(cell.text), len(cell.text), None)]:
        if start < position:
            continue
        text = cell.text[position:start]
        if follows and (tail := _AFTER_SOURCE.match(text)):
            text = text[tail.end() :]
        if url is not None:
            text = _BEFORE_SOURCE.sub("", text.rstrip())
        text = unicodedata.normalize("NFC", _SPACES.sub(" ", text))
        text = _LINE_BREAK.sub("\n", text).strip()
        if text or url:
            yield _Example(position, start, text, url or "")
            follows = True
        position = end


def _unclosed(form: str, closer: str) -> bool:
    """Tell whether ``form`` opened what ``closer`` closes."""
    openers = _OPENERS.get(closer, "")
    if openers == closer:
        return form.count(closer) % 2 == 1
    opened = sum(map(form.count, openers))
    closed = sum(form.count(c) for c, o in _OPENERS.items() if o == openers)
    return opened > closed


def _form(text: str) -> str:
    """Strip the edges of a form, but not what closes its inside."""
    if not (form := text.strip(_EDGE)):
        return ""
    for char in text[text.index(form) + len(form) :]:
        if _unclosed(form, char):
            form += char
    return form


def _length(text: str) -> int:
    """Count the letters and digits."""
    return sum(map(str.isalnum, text))


def _bare(text: str) -> str:
    """Return the letters and digits without case and diacritics."""
    decomposed = unicodedata.normalize("NFD", text.lower())
    return "".join(filter(str.isalnum, decomposed))


def _shares_no_letters(form: str, headword: str) -> bool:
    """Tell a form with another start and no trigram of the word."""
    form, headword = _bare(form), _bare(headword)
    return form[:2] != headword[:2] and not any(
        headword[i : i + 3] in form for i in range(len(headword) - 2)
    )


def _unbalanced(form: str) -> bool:
    """Tell a lone quote or bracket, or a doubled comma."""
    return (
        ",," in form
        or len(_DOUBLE_QUOTES.findall(form)) % 2 == 1
        or any(
            form.count(o) != form.count(c)
            for o, c in ("()", "[]", "{}", "\u00ab\u00bb")
        )
    )


def form_defect(form: str, headword: str) -> str:
    """Return why ``form`` is no form of ``headword``, or nothing."""
    words, own = len(_WORD.findall(form)), len(_WORD.findall(headword))
    checks = (
        (
            FORM_FRAGMENT_REASON,
            1 < own > words
            and _length(form) < _FRAGMENT_SHARE * _length(headword),
        ),
        (
            UNRELATED_FORM_REASON,
            own == 1
            and _length(headword) > len("ab")
            and _shares_no_letters(form, headword),
        ),
        (PHRASE_NOT_FORM_REASON, words - own >= _EXTRA_WORDS),
        (MALFORMED_FORM_REASON, _unbalanced(form)),
    )
    return next((reason for reason, hit in checks if hit), "")


def _forms(cell: _Cell, start: int, end: int) -> Iterator[str]:
    """Yield the distinct bold forms between ``start`` and ``end``."""
    found = (
        _form(_plain(cell.text[first:last]))
        for first, last in cell.bold
        if start <= first < end
    )
    yield from dict.fromkeys(filter(None, found))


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

    def cells(self) -> tuple[str, str, str]:
        """Return the cells of the reference table."""
        return json_text(self.target), self.homonym, self.sense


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
    return _Target(*split_homonym(found), sense)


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


def _variants(text: str, html: str, index: UwIndex) -> Iterator[str]:
    """Yield the variant cells of a variants cell."""
    plain, _ = _cell_links(text, html)
    for line in filter(None, map(_plain, plain.split("\n"))):
        if _REFERENCE_CELL.match(line) or _is_sentence(line):
            msg = f"No variant: {line!r}"
            raise ValueError(msg)
        for start, end in _spans(line, index, _parenthesized(line)):
            if piece := line[start:end].strip():
                yield json_text(piece)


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


def _value(row: Mapping[str, str], column: str) -> str:
    """Return the decoded string of a JSON cell, else nothing."""
    cell = row.get(column, "")
    return str(json.loads(cell) or "") if cell else ""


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
    path: Path, columns: Sequence[str], dropped: Mapping[str, str]
) -> dict[int, list[dict[str, str]]]:
    """Read a long table, grouped by its ``record_row``.

    ``dropped`` names the columns left out of the file, with their cell.
    """
    stored = [name for name in columns if name not in dropped]
    rows: dict[int, list[dict[str, str]]] = {}
    for batch in read_tsv_batches_arrow(path, stored):
        for values in zip(
            *(str_column(batch, name) for name in stored), strict=True
        ):
            cells = {**dropped, **dict(zip(stored, values, strict=True))}
            item = {name: _decoded(name, cells[name]) for name in columns}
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
                entry.get(DROPPED_COLUMNS_KEY, {}),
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
            }
            cells.pop("target", None)
            cells[ENTRY_REFERENCES] = json_text([target])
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
        examples = self._tables.get(EXAMPLES_TABLE, {}).get(row_num, [])
        cells[SENSE_EXAMPLES] = (
            json_text([item["text"] for item in examples]) if examples else ""
        )
