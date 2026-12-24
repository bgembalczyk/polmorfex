"""Reading of Kaikki PL sense numbers and their ranges."""

import json


def decode_sense(cell: str) -> str:
    """Decode a ``senses.sense_index`` cell to a plain string."""
    if not cell or cell == "null":
        return ""
    value = json.loads(cell)
    if isinstance(value, list) and len(value) == 1:
        value = value[0]
    return value if isinstance(value, str) else ""


def _numbers(text: str) -> tuple[int, ...]:
    """Parse ``N`` or ``N.x`` into a tuple of numbers."""
    return tuple(int(part) for part in text.strip().split("."))


def covers(value: str, sense: str) -> bool | None:
    """Tell whether ``value`` covers ``sense``; ``None`` if unreadable.

    ``value`` is a comma list of numbers and ``a-b`` ranges. ``N``
    stands for every ``N.x``; a range without an end keeps its start.
    """
    try:
        wanted = _numbers(sense)
        bounds = []
        for part in value.split(","):
            start, _, end = part.partition("-")
            first = _numbers(start)
            bounds.append((first, _numbers(end) if end.strip() else first))
    except ValueError:
        return None
    return any(
        wanted >= first and wanted[: len(last)] <= last
        for first, last in bounds
    )
