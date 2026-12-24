"""The ``Annotation`` class."""

from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING

from polmorfex.core.constants import EMPTY_CELL
from polmorfex.core.morphology import MORPH_SEPARATOR
from polmorfex.core.source_flags import spec_of
from polmorfex.pipeline.manual_segmentations.constants import (
    AGREES,
    ALTERNATIVE_SEPARATOR,
    DEFERRED,
    DIFFERS,
    HEURISTIC_DIFFERS,
    LEMMA_SEPARATOR,
    NO_HEURISTIC,
    NO_SPANS,
    NOT_A_PARTITION,
    NOT_IN_STAGE_04,
    TEXT_DIFFERS,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from polmorfex.pipeline.manual_segmentations.named_tuples import (
        AnnotationRow,
    )
    from polmorfex.readers import Entry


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

    @classmethod
    def from_row(
        cls,
        source: str,
        rows: Sequence[Entry | AnnotationRow],
    ) -> Annotation:
        """Turn the Stage 00c record rows into one annotation.

        A form has a row for each of its lemmas; the first one has
        the lemmas of the form together, and every one has the part
        of speech and the grammatical features of its own lemma.
        """
        # Local import: functions.py imports Annotation from this
        # module at module level, so a top-level import would be
        # circular.
        from polmorfex.pipeline.manual_segmentations.functions import (  # noqa: PLC0415
            intervals,
            partition,
        )

        first = rows[0]
        word = first.form
        lemmas = tuple(
            part.lower()
            for part in (first.inflection[0] if first.inflection else ())
            if part
        )
        analyses = [row.analyses[0] for row in rows if row.analyses]
        features = "||".join(
            "|".join(f"{f.name}={f.value}" for f in a.features)
            for a in analyses
        )
        if not features.strip("|"):
            features = ""
        make = partial(
            cls,
            source,
            word,
            lemmas,
            "|".join(a.pos for a in analyses) or EMPTY_CELL,
            spec_of(source).annotation,
            EMPTY_CELL,
            EMPTY_CELL,
            features=features,
        )
        raw = [{"span": list(morph.span)} for morph in first.morphs]
        if not raw:
            return make(reason=NO_SPANS)
        segments = partition(word, raw)
        if segments is None:
            return make(reason=NOT_A_PARTITION)
        morphs = tuple(
            "".join(word[i] for i in sorted(item["span"])) for item in segments
        )
        written = tuple(part.strip() for part in first.segmentation.split("+"))
        if [m.casefold() for m in morphs] != [w.casefold() for w in written]:
            return make(reason=TEXT_DIFFERS)
        return make(
            segments=morphs,
            spans=tuple(intervals(item["span"]) for item in segments),
        )

    def family_keys(self) -> tuple[str, ...]:
        """Return the lemmas deciding the family of the annotation."""
        return self.lemmas or (self.word.lower(),)

    def classify(self, found: list[tuple[str, str]]) -> tuple[str, str]:
        """Return the status of the annotation and its reason."""
        if self.reason:
            return DEFERRED, self.reason
        if not found:
            return NO_HEURISTIC, NOT_IN_STAGE_04
        morphs = MORPH_SEPARATOR.join(self.segments).casefold()
        if any(candidate.casefold() == morphs for candidate, _ in found):
            return AGREES, EMPTY_CELL
        return DIFFERS, HEURISTIC_DIFFERS

    def as_row(
        self,
        split: str,
        alternatives: list[str],
        found: list[tuple[str, str]],
    ) -> tuple[str, str]:
        """Render the annotation as a table row and its status."""
        # Local import: functions.py imports Annotation from this
        # module at module level, so a top-level import would be
        # circular.
        from polmorfex.pipeline.manual_segmentations.functions import (  # noqa: PLC0415
            format_spans,
        )

        status, reason = self.classify(found)
        usable = not self.reason
        cells = (
            self.word,
            LEMMA_SEPARATOR.join(self.lemmas) or EMPTY_CELL,
            self.pos,
            self.features or EMPTY_CELL,
            MORPH_SEPARATOR.join(self.segments) if usable else EMPTY_CELL,
            format_spans(self.spans) if usable else EMPTY_CELL,
            MORPH_SEPARATOR.join(self.labels)
            if any(self.labels)
            else EMPTY_CELL,
            str(len(self.segments)),
            self.source,
            self.annotation or EMPTY_CELL,
            self.annotator,
            self.confidence,
            ALTERNATIVE_SEPARATOR.join(alternatives) or EMPTY_CELL,
            split,
            status,
            reason,
            ALTERNATIVE_SEPARATOR.join(
                f"{morphs}@{origin}" for morphs, origin in found
            )
            or EMPTY_CELL,
        )
        return "\t".join(cells), status
