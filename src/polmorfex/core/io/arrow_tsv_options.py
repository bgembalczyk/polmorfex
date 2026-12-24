"""Arrow CSV options for reading selected TSV columns."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pyarrow.csv as pacsv


@dataclass(frozen=True, slots=True)
class ArrowTsvOptions:
    """Parse and convert options of the Arrow CSV reader."""

    parse: pacsv.ParseOptions
    convert: pacsv.ConvertOptions
