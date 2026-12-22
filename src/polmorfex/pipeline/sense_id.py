"""Split and restore hyphen-delimited Kaikki ``senses.id`` columns."""

import json
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, cast

from polmorfex.pipeline.singleton_lists import json_text

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    import pyarrow as pa

SENSE_ID_COLUMN = "senses.id"
SPLIT_ID_COLUMNS_KEY = "split_id_columns"
SENSE_ID_SEPARATOR = "-"
SENSE_ID_HASH_COLUMN = "senses.id.hash"
SENSE_ID_COLUMNS: tuple[str, ...] = (
    "senses.id.edition",
    "senses.id.word",
    "senses.id.lang",
    "senses.id.pos",
    SENSE_ID_HASH_COLUMN,
)
SENSE_ID_CONSTANTS: dict[str, dict[str, str]] = {
    "kaikki_enwiktionary": {
        "senses.id.edition": "en",
        "senses.id.lang": "pl",
    },
    "kaikki_plwiktionary": {
        "senses.id.edition": "pl",
        "senses.id.lang": "pl",
    },
}
SPLIT_ID_SOURCES = frozenset(SENSE_ID_CONSTANTS)

# Wiktextract sense IDs join 5 fields with "-"; the word and hash may
# contain hyphens, POS may contain underscores (e.g. adv_phrase), and
# collision hashes exceed 8 characters (e.g. ~TxGyYXK1).
_SENSE_ID_RE = re.compile(
    r"^([a-z]+)-(.+)-([a-z]+)-([a-z_]+)-([A-Za-z0-9~-]{8,})$"
)


@dataclass(frozen=True, slots=True)
class DerivedIdPart:
    """Rule deriving a split ID part from another row column."""

    from_column: str
    replace: tuple[str, str] | None = None

    def compute(self, row: Mapping[str, str]) -> str:
        """Compute the expected decoded part string from ``row``."""
        raw = row.get(self.from_column, "")
        if not raw:
            return ""
        text = str(json.loads(raw))
        if self.replace is not None:
            old, new = self.replace
            text = text.replace(old, new)
        return text


@dataclass(frozen=True, slots=True)
class SplitIdSpec:
    """Physical storage and invariants for a split sense-ID column."""

    all_parts: tuple[str, ...]
    stored_parts: tuple[str, ...]
    constants: dict[str, str]
    derived: dict[str, DerivedIdPart]
    separator: str = SENSE_ID_SEPARATOR

    def metadata(self) -> dict[str, Any]:
        """Build ``split_id_columns`` SUMMARY metadata."""
        meta: dict[str, Any] = {
            "columns": list(self.stored_parts),
            "separator": self.separator,
        }
        if self.stored_parts != self.all_parts:
            meta["parts"] = list(self.all_parts)
        if self.constants:
            meta["constants"] = dict(self.constants)
        if self.derived:
            derived_meta: dict[str, Any] = {}
            for part_col, rule in self.derived.items():
                entry: dict[str, Any] = {"from_column": rule.from_column}
                if rule.replace is not None:
                    entry["replace"] = list(rule.replace)
                derived_meta[part_col] = entry
            meta["derived"] = derived_meta
        return meta


def split_id_columns_for(
    source: str,
    columns: Sequence[str],
    *,
    mapped: Mapping[str, str] | None = None,
) -> dict[str, SplitIdSpec]:
    """Return ``{source_col: spec}`` rules for ``source``."""
    if source not in SPLIT_ID_SOURCES or SENSE_ID_COLUMN not in columns:
        return {}
    constants = SENSE_ID_CONSTANTS[source]
    present = set(columns)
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
    return {
        SENSE_ID_COLUMN: SplitIdSpec(
            all_parts=SENSE_ID_COLUMNS,
            stored_parts=stored,
            constants=dict(constants),
            derived=derived,
        )
    }


def _split_sense_id_parts(cell: str) -> tuple[str, ...] | None:
    """Decode ``senses.id`` cell into five raw strings, or None."""
    if not cell:
        return None
    value = json.loads(cell)
    if value is None:
        return None
    if not isinstance(value, str):
        msg = f"Expected string for {SENSE_ID_COLUMN}, got {value!r}"
        raise TypeError(msg)
    match = _SENSE_ID_RE.match(value)
    if match is None:
        msg = f"Unexpected {SENSE_ID_COLUMN} format: {value!r}"
        raise ValueError(msg)
    return tuple(str(part) for part in match.groups())


def split_sense_id_cell(cell: str) -> tuple[str, ...]:
    """Split a JSON-encoded ``senses.id`` cell into five JSON cells."""
    parts = _split_sense_id_parts(cell)
    if parts is None:
        return ("",) * len(SENSE_ID_COLUMNS)
    return tuple(json_text(part) for part in parts)


def _extract_stored_id_parts(
    cell: str, row: Mapping[str, str], spec: SplitIdSpec
) -> tuple[str, ...]:
    """Validate invariants and return stored JSON cells for ``spec``."""
    parts = _split_sense_id_parts(cell)
    if parts is None:
        return ("",) * len(spec.stored_parts)
    by_name = dict(zip(spec.all_parts, parts, strict=True))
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
    return tuple(json_text(by_name[col]) for col in spec.stored_parts)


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
                _extract_stored_id_parts(row.get(col, ""), row, spec)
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


def _join_json_parts(parts: Sequence[str], separator: str) -> str:
    """Rejoin JSON-encoded string parts into one JSON-encoded cell."""
    if not any(parts):
        return ""
    decoded = [str(json.loads(part)) for part in parts]
    return json_text(separator.join(decoded))


def _derive_part_value(
    cells: Mapping[str, str], rule: Mapping[str, Any]
) -> str:
    """Derive one decoded ID part string from ``cells`` metadata."""
    raw = cells.get(str(rule["from_column"]), "")
    if not raw:
        return ""
    text = str(json.loads(raw))
    if replace := rule.get("replace"):
        text = text.replace(str(replace[0]), str(replace[1]))
    return text


def restore_split_id_cells(
    cells: dict[str, str], meta: Mapping[str, Any]
) -> None:
    """Recombine split ID columns in ``cells`` in place.

    Supports both reduced metadata (``parts``, ``constants``,
    ``derived``) and legacy multi-column metadata (``columns`` only).
    """
    for target, spec in meta.items():
        stored_cols = tuple(str(col) for col in spec["columns"])
        separator = str(spec.get("separator", SENSE_ID_SEPARATOR))
        stored_values = {col: cells.pop(col, "") for col in stored_cols}
        if not any(stored_values.values()):
            cells[target] = ""
            continue
        all_parts = tuple(str(col) for col in spec.get("parts", stored_cols))
        constants: Mapping[str, str] = spec.get("constants", {})
        derived: Mapping[str, Mapping[str, Any]] = spec.get("derived", {})
        decoded: list[str] = []
        for part_col in all_parts:
            if part_col in stored_values:
                decoded.append(str(json.loads(stored_values[part_col])))
            elif part_col in constants:
                decoded.append(str(constants[part_col]))
            elif part_col in derived:
                decoded.append(_derive_part_value(cells, derived[part_col]))
            else:
                msg = (
                    f"Missing reconstruction rule for {part_col!r} "
                    f"in {target!r}"
                )
                raise KeyError(msg)
        cells[target] = json_text(separator.join(decoded))


def collapse_column_names(
    columns: Sequence[str], meta: Mapping[str, Any]
) -> list[str]:
    """Replace split part columns with their logical source column."""
    if not meta:
        return list(columns)
    first_to_target: dict[str, tuple[str, set[str]]] = {}
    all_parts: set[str] = set()
    for target, spec in meta.items():
        part_cols = [str(col) for col in spec["columns"]]
        part_set = set(part_cols)
        first_to_target[part_cols[0]] = (target, part_set)
        all_parts.update(part_set)
    collapsed: list[str] = []
    for col in columns:
        if col in first_to_target:
            collapsed.append(first_to_target[col][0])
        elif col not in all_parts:
            collapsed.append(col)
    return collapsed


def key_read_columns(
    key_col: str, key_meta: Mapping[str, Any] | None
) -> list[str]:
    """Return physical TSV columns needed to reconstruct ``key_col``."""
    if key_meta:
        return [str(col) for col in key_meta["columns"]]
    return [key_col]


def key_values_from_batch(
    batch: pa.RecordBatch,
    key_col: str,
    key_meta: Mapping[str, Any] | None,
) -> list[str]:
    """Read or rejoin logical key values from one PyArrow batch."""
    if not key_meta:
        return cast("list[str]", batch.column(key_col).to_pylist())
    part_cols = [str(col) for col in key_meta["columns"]]
    separator = str(key_meta.get("separator", SENSE_ID_SEPARATOR))
    columns = [
        cast("list[str]", batch.column(col).to_pylist()) for col in part_cols
    ]
    return [
        _join_json_parts(parts, separator)
        for parts in zip(*columns, strict=True)
    ]
