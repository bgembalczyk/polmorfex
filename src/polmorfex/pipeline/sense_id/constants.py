"""Constants of the sense-ID package."""

import re
from typing import TYPE_CHECKING

from polmorfex.core.source_registry import SourceRegistry

if TYPE_CHECKING:
    from polmorfex.pipeline.sense_id.split_id_spec import SplitIdSpec

SENSE_ID_COLUMN = "senses.id"
SGJP_LEMMA_COLUMN = "lemma"
SGJP_LEMMA_SEPARATOR = ":"
SGJP_LEMMA_PARTS: tuple[str, ...] = ("lemma", "homonym")
SGJP_LEMMA_OPTIONAL: tuple[str, ...] = ("homonym",)
SPLIT_ID_COLUMNS_KEY = "split_id_columns"
SENSE_ID_SEPARATOR = "-"
TWO_PARTS = 2
SENSE_ID_HASH_COLUMN = "senses.id.hash"
SENSE_ID_COLUMNS: tuple[str, ...] = (
    "senses.id.edition",
    "senses.id.word",
    "senses.id.lang",
    "senses.id.pos",
    SENSE_ID_HASH_COLUMN,
)
SENSE_ID_CONSTANTS: SourceRegistry[dict[str, str]] = SourceRegistry(
    "SENSE_ID_CONSTANTS",
    {},
)

# Wiktextract sense IDs join 5 fields with "-"; the word and hash may
# contain hyphens, POS may contain underscores (e.g. adv_phrase), and
# collision hashes exceed 8 characters (e.g. ~TxGyYXK1).
SENSE_ID_RE = re.compile(
    r"^(?P<lang>[a-z]+)-(?P<word>.+)-(?P<kind>[a-z]+)"
    r"-(?P<pos>[a-z_]+)-(?P<hash>[A-Za-z0-9~-]{8,})$"
)
# SGJP lemmas have an optional single-colon homonym suffix.
SGJP_LEMMA_RE = re.compile(r"^(?P<lemma>[^:]+)(?::(?P<homonym>[^:]+))?$")

# Further split columns of a source, by column name.
EXTRA_SPLIT_IDS: SourceRegistry[dict[str, SplitIdSpec]] = SourceRegistry(
    "EXTRA_SPLIT_IDS"
)

__all__ = [
    "EXTRA_SPLIT_IDS",
    "SENSE_ID_COLUMN",
    "SENSE_ID_COLUMNS",
    "SENSE_ID_CONSTANTS",
    "SENSE_ID_HASH_COLUMN",
    "SENSE_ID_RE",
    "SENSE_ID_SEPARATOR",
    "SGJP_LEMMA_COLUMN",
    "SGJP_LEMMA_OPTIONAL",
    "SGJP_LEMMA_PARTS",
    "SGJP_LEMMA_RE",
    "SGJP_LEMMA_SEPARATOR",
    "SPLIT_ID_COLUMNS_KEY",
    "TWO_PARTS",
]
