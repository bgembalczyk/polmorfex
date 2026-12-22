"""The span of one ``tok`` of a broken document."""


class Span:
    """The text of one ``tok`` of a broken document, and its place."""

    def __init__(self, start: int, sentence: int | None) -> None:
        """Start a ``tok`` at ``start`` in a sentence (or none)."""
        self.start = start
        self.end: int | None = None
        self.sentence = sentence
        self.ns = False
