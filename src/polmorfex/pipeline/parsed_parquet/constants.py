"""Constants and Arrow schema of the ``parsed_parquet`` package."""

from typing import get_type_hints

import pyarrow as pa

from polmorfex.pipeline.nested_columns import arrow_type
from polmorfex.readers import Entry

PARQUET_FILENAME = "entries.parquet"
KEY_COLUMNS = ("form_key", "lemma_key")
PROVENANCE = ("source_table", "source_field")
# The columns every table has; the others are there if a value is.
REQUIRED = (
    "form",
    "token",
    "form_key",
    "sources",
    *PROVENANCE,
)
ROW_GROUP_SIZE = 65_536
READ_BATCH_SIZE = 16_384
LINK = pa.struct(
    [
        pa.field(name, pa.string(), nullable=False)
        for name in ("word", "other", "relation")
    ]
)
INFLECTION = pa.struct(
    [
        pa.field("lemmas", pa.list_(pa.string()), nullable=False),
        pa.field("meta", pa.int64(), nullable=False),
        pa.field("tag", pa.string(), nullable=False),
    ]
)
FIELD_TYPES = {
    "token": pa.bool_(),
    "links": pa.list_(LINK),
    "inflection": INFLECTION,
}
HINTS = get_type_hints(Entry)
# The fields that are not text; those after ``homonym`` are nested.
NESTED = tuple(
    name
    for name in Entry._fields[Entry._fields.index("homonym") + 1 :]
    if HINTS[name] is not str
)
SCHEMA = pa.schema(
    [
        pa.field(
            name,
            FIELD_TYPES[name]
            if name in FIELD_TYPES
            else arrow_type(HINTS.get(name, str)),
            nullable=name == "inflection" or name in NESTED,
        )
        for name in (*Entry._fields, *KEY_COLUMNS, "sources", *PROVENANCE)
    ]
)
EMPTY_ENTRY = Entry("")
