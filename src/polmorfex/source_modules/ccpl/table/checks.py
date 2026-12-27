"""Record checks of the ``ccpl_table`` stage."""

from typing import Any


def check(*, valid: bool, record: dict[str, Any]) -> None:
    """Refuse a record whose content the columns would not keep."""
    if not valid:
        msg = f"CCPL record has content outside the columns: {record}"
        raise ValueError(msg)
