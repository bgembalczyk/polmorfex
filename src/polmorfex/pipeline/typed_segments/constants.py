"""Constants and Arrow schema of the typed segments storage."""

import pyarrow as pa

BATCH_SIZE = 65_536
STREAM_RANGES_KEY = b"polmorfex_stream_ranges"

PIECE_TYPE = pa.struct(
    [
        pa.field("morph", pa.string(), nullable=False),
        pa.field("role", pa.string(), nullable=False),
        pa.field("origin", pa.string(), nullable=False),
        pa.field("canonical", pa.string(), nullable=False),
    ]
)

TYPED_SEGMENTS_SCHEMA = pa.schema(
    [
        pa.field("word", pa.string(), nullable=False),
        pa.field("base_lemma", pa.string(), nullable=False),
        pa.field("analysis_source", pa.string(), nullable=False),
        pa.field("is_citation", pa.bool_(), nullable=False),
        pa.field("proper", pa.bool_(), nullable=False),
        pa.field("pos", pa.string(), nullable=False),
        pa.field("source_mask", pa.int64(), nullable=False),
        pa.field("nkjp1m_freq", pa.int64(), nullable=False),
        pa.field("tags", pa.string(), nullable=False),
        pa.field("zero_ending", pa.bool_(), nullable=False),
        pa.field("has_infl_prefix", pa.bool_(), nullable=False),
        pa.field("segments", pa.list_(PIECE_TYPE), nullable=False),
    ]
)
