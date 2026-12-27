"""Type aliases of the pipeline stages."""

from typing import TYPE_CHECKING

import pyarrow as pa

if TYPE_CHECKING:
    from collections.abc import Sequence


# Parquet row and row-group batch types
type ParquetRow = tuple[object, ...]
type ParquetBatch = Sequence[ParquetRow]

# Why a record of Stage 00b goes aside: the reason and the columns
# which caused it.
type Hit = tuple[str, tuple[str, ...]]


# Arrow types of the scalar Python types, keyed by the Python type.
SCALARS: dict[type, pa.DataType] = {
    str: pa.string(),
    int: pa.int64(),
    bool: pa.bool_(),
}
