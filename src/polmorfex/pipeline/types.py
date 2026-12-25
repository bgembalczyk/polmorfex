"""Type aliases of the pipeline stages."""

from typing import TYPE_CHECKING

import pyarrow as pa

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from polmorfex.pipeline.word_extraction.raw_source import RawSource
    from polmorfex.pipeline.word_extraction.word_table import WordTable


# Word extraction types
type Extractor = Callable[[RawSource, WordTable], None]


# Parquet row and row-group batch types
type ParquetRow = tuple[object, ...]
type ParquetBatch = Sequence[ParquetRow]


# Arrow types of the scalar Python types, keyed by the Python type.
SCALARS: dict[type, pa.DataType] = {
    str: pa.string(),
    int: pa.int64(),
    bool: pa.bool_(),
}
