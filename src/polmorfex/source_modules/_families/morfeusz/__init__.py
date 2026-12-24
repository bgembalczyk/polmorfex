"""Shared code of the Morfeusz source family (SGJP and PoliMorf)."""

from polmorfex.source_modules._families.morfeusz.adapter import morfeusz
from polmorfex.source_modules._families.morfeusz.tab_reader import TabReader

__all__ = ["TabReader", "morfeusz"]
