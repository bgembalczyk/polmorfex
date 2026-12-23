"""Registries of the ``source_words`` stage."""

from polmorfex.core.source_flags.registry import (
    SourceRegistry,
)
from polmorfex.pipeline import ccpl_table, lifted_tables
from polmorfex.pipeline.constants import PARTITIONS
from polmorfex.pipeline.source_words.reshape import Reshape
from polmorfex.pipeline.token_rows import TokenRows

TOKEN_ROWS = SourceRegistry(
    "TOKEN_ROWS",
    {
        "nkjp1m": TokenRows(
            ("cposes", "lemmas", "nps", "poses", "tags", "tokens"),
            shared=("dataset",),
        ),
    },
)
RESHAPED = {
    "ccpl": Reshape(
        lambda _: list(ccpl_table.COLUMNS),
        lambda _: list(ccpl_table.JSON_COLUMNS),
        lambda _: ccpl_table.split_record,
        lambda _: {},
        ccpl_table.TOKEN_ROWS,
    ),
    **{
        source: Reshape.lifted(
            source, TOKEN_ROWS.get(source), PARTITIONS.get(source)
        )
        for source in lifted_tables.LIFTS
    },
}
