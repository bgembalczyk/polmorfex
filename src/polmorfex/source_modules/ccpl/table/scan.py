"""The scan of the ``tok`` elements of a document that is not XML."""

from typing import TYPE_CHECKING

from polmorfex.source_modules.ccpl.table.constants import MARKS
from polmorfex.source_modules.ccpl.table.span import Span

if TYPE_CHECKING:
    import re


class Scan:
    """The ``tok`` elements of a document that is not XML.

    A ``tok`` ends at its ``</tok>``, or where the next ``tok`` or the
    end of the sentence begins. ``closed`` has the sentences that were
    closed by their own tag.
    """

    def __init__(self, raw_xml: str) -> None:
        """Cut the ``tok`` elements out of ``raw_xml``."""
        self.spans: list[Span] = []
        self.closed: set[int] = set()
        self.sentence: int | None = None
        self.count = 0
        self.opened: Span | None = None
        for mark in MARKS.finditer(raw_xml):
            self.read(mark)
        self.finish(len(raw_xml))

    def read(self, mark: re.Match[str]) -> None:
        """Take a mark of the document into account."""
        name = mark.group()
        if name == "</tok>":
            self.finish(mark.end())
        elif name.startswith("<ns"):
            if self.spans and self.spans[-1].sentence == self.sentence:
                self.spans[-1].ns = True
        else:
            self.finish(mark.start())
            if name == "<tok>":
                span = Span(mark.start(), self.sentence)
                self.opened = span
                self.spans.append(span)
            elif name == "</sentence>":
                if self.sentence is not None:
                    self.closed.add(self.sentence)
                self.sentence = None
            else:
                self.count += 1
                self.sentence = self.count

    def finish(self, end: int) -> None:
        """End the ``tok`` that is open at ``end``."""
        if self.opened is not None:
            self.opened.end = end
            self.opened = None
