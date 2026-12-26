"""Token context of the CCPL cleanup code."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CcplTokenContext:
    """Adjacent-token flags inside one CCPL sentence."""

    prev_is_hash_ns: bool = False
    next_is_blank: bool = False
