"""Named tuples of the ``manual_segmentations`` stage."""

from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from polmorfex.core.types import Inflection
    from polmorfex.readers.base.entry import Analysis, Morph


class AnnotationRow(NamedTuple):
    """Lightweight projection of the fields ``Annotation.from_row``."""

    form: str
    segmentation: str
    inflection: Inflection | None
    analyses: tuple[Analysis, ...]
    morphs: tuple[Morph, ...]
