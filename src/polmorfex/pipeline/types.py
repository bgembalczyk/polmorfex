"""Type aliases of the pipeline stages."""

from collections import Counter, defaultdict
from typing import TYPE_CHECKING

import pyarrow as pa

from polmorfex.core.types import Pair, RelationKey

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator
    from xml.etree import ElementTree as ET

    from polmorfex.core.io import TableInfo
    from polmorfex.pipeline.relation_partition import DerivMeta
    from polmorfex.pipeline.word_extraction.raw_source import RawSource
    from polmorfex.pipeline.word_extraction.word_table import WordTable
    from polmorfex.readers import Entry

type Chain = tuple[int, int, tuple[str, ...]]  # start, end, stems+interfixes


type ParentRel = tuple[str, str, str]  # base_lemma, morpheme, affix_type


# Inflectional segmentation types
type SlotKey = tuple[str, str, str, str]


type VerbBuckets = dict[str, dict[SlotKey, set[str]]]

# An inflection pair: word, lemma, and source mask.
type MaskedPair = tuple[str, str, int]

# Inflection pairs mapped to their source masks.
type PairMasks = dict[Pair, int]

# Corpus evidence for a form or pair: frequency and tags.
type RichMeta = tuple[int, str]


# Manual segmentation types
# A word to its morphs, the analysis that gave them, and whether a
# public sample may show it.
type Heuristic = dict[str, list[tuple[str, str, bool]]]


# Morph inventory types
type IdentityMeta = tuple[int, str, int, str]


type InflMeta = tuple[int, int, str]


# Morph stats types
type ExampleKey = tuple[int, int, int, str, int]


# Compound split types
# A compound as the part before the chain, the stem/interfix chain,
# and the part after it, read from the compounds table.
type CompoundSplit = tuple[str, str, str]  # before, chain, after

# A word mapped to its two-part derivational split (head, tail), as
# kept in the Stage 03b prefix and suffix segmentation tables.
type MorphSplits = dict[str, tuple[str, str]]


# Polish WFN types
type Derivations = dict[Pair, tuple[int, set[DerivMeta]]]


# Relations types
# A key of the stage 02 relation table; kept as an alias of the shared
# normalized relation type.
type Key = RelationKey
# A key and the name the source gives to the relation.
type Detail = tuple[str, str, str, str]


type Outside = list[tuple[tuple[str, ...], list[str] | None, bool]]


# Relation tables types
type WrittenTable = tuple[TableInfo, dict[str, object]]


# Word relations types
type WorkerOutput = tuple[
    int,
    dict[Pair, int],
    dict[Pair, int],
    dict[Pair, str],
    set[Pair],
]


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
type SenseRelation = tuple[str, str, ET.Element, str, Row]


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
