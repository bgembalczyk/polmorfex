"""Functions of the sense-ID package."""

import json
from typing import TYPE_CHECKING, Any

from polmorfex.core.io import json_text
from polmorfex.pipeline.sense_id.constants import (
    EXTRA_SPLIT_IDS,
    SENSE_ID_COLUMN,
    SENSE_ID_COLUMNS,
    SENSE_ID_CONSTANTS,
    TWO_PARTS,
)
from polmorfex.pipeline.sense_id.derived_id_part import DerivedIdPart
from polmorfex.pipeline.sense_id.split_id_spec import SplitIdSpec

if TYPE_CHECKING:
    import re
    from collections.abc import Mapping, Sequence


def split_id_columns_for(
    source: str,
    columns: Sequence[str],
    *,
    mapped: Mapping[str, str] | None = None,
) -> dict[str, SplitIdSpec]:
    """Return ``{source_col: spec}`` rules for ``source``."""
    present = set(columns)
    specs: dict[str, SplitIdSpec] = {}
    if source in SENSE_ID_CONSTANTS and SENSE_ID_COLUMN in present:
        constants = SENSE_ID_CONSTANTS[source]
        mapped_cols = mapped or {}
        derived: dict[str, DerivedIdPart] = {}
        if "word" in present:
            derived["senses.id.word"] = DerivedIdPart("word", (" ", "_"))
        if "pos" in present or (
            "pos" in mapped_cols and mapped_cols["pos"] in present
        ):
            derived["senses.id.pos"] = DerivedIdPart("pos")
        omitted = set(constants) | set(derived)
        stored = tuple(col for col in SENSE_ID_COLUMNS if col not in omitted)
        specs[SENSE_ID_COLUMN] = SplitIdSpec(
            all_parts=SENSE_ID_COLUMNS,
            stored_parts=stored,
            constants=dict(constants),
            derived=derived,
        )
    specs.update(
        {
            column: spec
            for column, spec in EXTRA_SPLIT_IDS.get(source, {}).items()
            if column in present
        }
    )
    return specs


def split_id_parts(
    cell: str, column: str, pattern: re.Pattern[str]
) -> tuple[str, ...] | None:
    """Decode a JSON string cell via ``pattern`` into raw parts."""
    if not cell:
        return None
    value = json.loads(cell)
    if value is None:
        return None
    if not isinstance(value, str):
        msg = f"Expected string for {column}, got {value!r}"
        raise TypeError(msg)
    match = pattern.match(value)
    if match is None:
        msg = f"Unexpected {column} format: {value!r}"
        raise ValueError(msg)
    return tuple("" if part is None else str(part) for part in match.groups())


def split_plain_parts(
    cell: str, spec: SplitIdSpec, column: str
) -> tuple[str, ...] | None:
    """Split a non-JSON cell using fast partition when applicable."""
    if not cell:
        return None
    if (
        len(spec.all_parts) == TWO_PARTS
        and spec.stored_parts == spec.all_parts
        and spec.optional_parts == (spec.all_parts[1],)
    ):
        head, sep, tail = cell.partition(spec.separator)
        if not head:
            msg = f"Empty prefix in {column}: {cell!r}"
            raise ValueError(msg)
        if sep:
            if not tail:
                msg = f"Empty suffix in {column}: {cell!r}"
                raise ValueError(msg)
            if spec.separator in tail:
                msg = (
                    f"Multiple {spec.separator!r} separators in "
                    f"{column}: {cell!r}"
                )
                raise ValueError(msg)
        return head, tail
    match = spec.pattern.match(cell)
    if match is None:
        msg = f"Unexpected {column} format: {cell!r}"
        raise ValueError(msg)
    return tuple("" if part is None else str(part) for part in match.groups())


def validate_id_invariants(
    by_name: Mapping[str, str],
    cell: str,
    row: Mapping[str, str],
    spec: SplitIdSpec,
) -> None:
    """Validate constant and derived invariants for a split ID cell."""
    for part_col, expected in spec.constants.items():
        actual = by_name[part_col]
        if actual != expected:
            msg = (
                f"Invariant violated for {part_col}: "
                f"got {actual!r}, expected {expected!r} in {cell!r}"
            )
            raise ValueError(msg)
    for part_col, rule in spec.derived.items():
        actual = by_name[part_col]
        expected = rule.compute(row)
        if actual != expected:
            msg = (
                f"Invariant violated for {part_col}: "
                f"got {actual!r}, expected {expected!r} "
                f"(from {rule.from_column}) in {cell!r}"
            )
            raise ValueError(msg)


def extract_stored_id_parts(
    cell: str, row: Mapping[str, str], spec: SplitIdSpec, column: str
) -> tuple[str, ...]:
    """Validate invariants and return stored cells for ``spec``."""
    parts = (
        split_plain_parts(cell, spec, column)
        if not spec.json_encoded
        else split_id_parts(cell, column, spec.pattern)
    )
    if parts is None:
        return ("",) * len(spec.stored_parts)
    if not spec.json_encoded and not spec.constants and not spec.derived:
        if spec.stored_parts == spec.all_parts:
            return parts
        by_plain = dict(zip(spec.all_parts, parts, strict=True))
        return tuple(by_plain[col] for col in spec.stored_parts)
    by_name = dict(zip(spec.all_parts, parts, strict=True))
    validate_id_invariants(by_name, cell, row, spec)
    if not spec.json_encoded:
        return tuple(by_name[col] for col in spec.stored_parts)
    optional = frozenset(spec.optional_parts)
    return tuple(
        "" if col in optional and not by_name[col] else json_text(by_name[col])
        for col in spec.stored_parts
    )


def expand_column_names(
    columns: Sequence[str], splits: Mapping[str, SplitIdSpec]
) -> list[str]:
    """Replace each split column name with its physical columns."""
    if not splits:
        return list(columns)
    expanded: list[str] = []
    for col in columns:
        spec = splits.get(col)
        if spec is not None:
            expanded.extend(spec.stored_parts)
        else:
            expanded.append(col)
    return expanded


def expand_row_values(
    columns: Sequence[str],
    row: Mapping[str, str],
    splits: Mapping[str, SplitIdSpec],
) -> tuple[str, ...]:
    """Extract row values in order, expanding split ID columns."""
    if not splits:
        return tuple(row[col] for col in columns)
    values: list[str] = []
    for col in columns:
        spec = splits.get(col)
        if spec is not None:
            values.extend(
                extract_stored_id_parts(row.get(col, ""), row, spec, col)
            )
        else:
            values.append(row[col])
    return tuple(values)


def split_id_metadata(
    columns: Sequence[str], splits: Mapping[str, SplitIdSpec]
) -> dict[str, dict[str, Any]]:
    """Build ``split_id_columns`` SUMMARY metadata for ``columns``."""
    present = set(columns)
    return {
        col: spec.metadata() for col, spec in splits.items() if col in present
    }
