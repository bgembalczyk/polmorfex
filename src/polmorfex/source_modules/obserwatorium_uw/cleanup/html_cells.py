"""Parsing of HTML cells, source cuts and example sentences."""

import re
import unicodedata
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import TYPE_CHECKING, override

if TYPE_CHECKING:
    from collections.abc import Iterator


from polmorfex.source_modules.obserwatorium_uw.cleanup.constants import (
    _AFTER_SOURCE,
    _BEFORE_SOURCE,
    _LINE_BREAK,
    _PLAIN_SOURCE,
    _SOURCE,
    _SOURCE_WORD,
    _SPACES,
    _UNLINKED_SOURCE,
    _ZERO_WIDTH,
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
