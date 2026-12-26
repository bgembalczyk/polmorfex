"""The text-cleanup spec class of the text-cleanup package."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from polmorfex.pipeline.text_cleanup.cell_correction import CellCorrection


@dataclass(frozen=True, slots=True)
class TextCleanupSpec:
    """Declarative text normalization rules for one Stage 00b source."""

    placeholder: str = ""
    placeholder_columns: tuple[str, ...] = ()
    ellipsis_columns: tuple[str, ...] = ()
    correction_key: str = ""
    corrections: tuple[CellCorrection, ...] = ()
    strip_zero_width: bool = False
    normalize_newlines: bool = False
    strip_plain_columns: tuple[str, ...] = ()
    strip_nested_json_columns: tuple[str, ...] = ()
    indent_columns: tuple[str, ...] = ()
