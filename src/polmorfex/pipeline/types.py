"""Type aliases of the pipeline stages."""

from collections import Counter, defaultdict
from typing import TYPE_CHECKING

import pyarrow as pa

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator
    from xml.etree.ElementTree import Element

    from polmorfex.pipeline.word_extraction.raw_source import RawSource
    from polmorfex.pipeline.word_extraction.word_table import WordTable
    from polmorfex.readers import Entry


# Words types
type Facts = defaultdict[str, set[tuple[str, str]]]
type Counts = Counter[tuple[str, str]]
type Removed = dict[str, list[tuple[str, str, str]]]


# Normalized words types
type Row = dict[str, str]
type Normalized = tuple[Entry, Row]
type Adapter = Callable[[Iterable[Row]], Iterator[Normalized]]
type RowAdapter = Callable[[Row], Iterator[Entry]]
# A plWordNet sense relation: source id, target id, the
# <SenseRelation> element, the relation kind, and the origin row.
type SenseRelation = tuple[str, str, Element, str, Row]


# Lifted tables types
type Keys = dict[str, tuple[str, ...]]
type Splitter = Callable[[Row], Row]


# Word extraction types
type Extractor = Callable[[RawSource, WordTable], None]


# Columnar storage types
type ArrowList = pa.ListArray[pa.Scalar[pa.DataType]]
type BatchReader = Callable[[], Iterator[pa.RecordBatch]]

# Arrow types of the scalar Python types, keyed by the Python type.
SCALARS: dict[type, pa.DataType] = {
    str: pa.string(),
    int: pa.int64(),
    bool: pa.bool_(),
}
