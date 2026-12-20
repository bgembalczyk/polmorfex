"""The ``Annotation`` class."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Annotation:
    """One manual segmentation of a form, or why it cannot be used."""

    source: str
    word: str
    lemmas: tuple[str, ...]
    pos: str
    annotation: str
    annotator: str
    confidence: str
    # The morphs in order, with the code point intervals of each one.
    segments: tuple[str, ...] = ()
    spans: tuple[tuple[tuple[int, int], ...], ...] = ()
    labels: tuple[str, ...] = ()
    # Why the annotation was set aside; empty if it can be used.
    reason: str = ""
    # The grammatical features of each lemma, as ``Name=Value``.
    features: str = ""
