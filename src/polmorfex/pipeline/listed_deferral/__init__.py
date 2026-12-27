"""Defer whole records of a main table on the user's lists.

A condition reads a cell as Stage 00b would write it. A record with a
value known to be wrong goes aside for that reason, before any of the
conditions, which also take correct data.

Re-exports the public API of the
:mod:`polmorfex.pipeline.listed_deferral` package.
"""

from polmorfex.pipeline.listed_deferral.condition import Condition
from polmorfex.pipeline.listed_deferral.record_lists import RecordLists
from polmorfex.pipeline.listed_deferral.registry import LISTED_CONDITIONS

__all__ = [
    "LISTED_CONDITIONS",
    "Condition",
    "RecordLists",
]
