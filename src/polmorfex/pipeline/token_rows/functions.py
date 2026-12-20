"""Functions of the ``token_rows`` stage."""

from typing import NoReturn


def refuse(detail: str) -> NoReturn:
    """Refuse a row that the token rows would not keep."""
    msg = f"Row cannot be written as token rows: {detail}"
    raise ValueError(msg)
