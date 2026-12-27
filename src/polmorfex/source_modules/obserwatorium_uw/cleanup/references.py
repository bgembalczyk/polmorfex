"""Reference targets, pointers and variants inside UW cells."""

import re
from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.io import json_text

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from polmorfex.source_modules.obserwatorium_uw.cleanup.index import UwIndex


from polmorfex.source_modules.obserwatorium_uw.cleanup.constants import (
    _CROSS_REFERENCE,
    _LIST_WORDS,
    _POINTER,
    _REFERENCE_CELL,
    _SENSE,
)
from polmorfex.source_modules.obserwatorium_uw.cleanup.html_cells import (
    _cell_links,
)
from polmorfex.source_modules.obserwatorium_uw.cleanup.text import (
    _plain,
    split_homonym,
)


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
