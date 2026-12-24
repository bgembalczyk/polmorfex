"""Shared code of the Morfeusz source family (SGJP and PoliMorf)."""

from polmorfex.readers.lexical.parsers import DATA_OFFSETS, RICH_PARSERS
from polmorfex.source_modules._families.morfeusz.adapter import morfeusz
from polmorfex.source_modules._families.morfeusz.functions import (
    find_tab_data_offset,
)
from polmorfex.source_modules._families.morfeusz.parsers import (
    parse_tab,
    parse_tab_rich,
)
from polmorfex.source_modules._families.morfeusz.tab_reader import TabReader

RICH_PARSERS[parse_tab] = parse_tab_rich
DATA_OFFSETS[parse_tab] = find_tab_data_offset

__all__ = ["TabReader", "morfeusz", "parse_tab", "parse_tab_rich"]
