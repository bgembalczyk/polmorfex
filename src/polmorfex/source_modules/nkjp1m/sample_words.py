"""The words of an NKJP1M record, for the Stage 00a samples."""

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Mapping


def nkjp_words(record: Mapping[str, Any]) -> list[str]:
    """Return the tokens of an NKJP1M sentence."""
    tokens = record.get("tokens")
    return [t for t in tokens if t] if isinstance(tokens, list) else []
