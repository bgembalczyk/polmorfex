"""Split and restore hyphen-delimited Kaikki identifier columns."""

import json
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, cast

from polmorfex.core.source_flags.registry import (
    SourceRegistry,
)
from polmorfex.pipeline.singleton_lists import json_text

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

    import pyarrow as pa

SENSE_ID_COLUMN = "senses.id"
INFLECTION_TEMPLATE_NAME_COLUMN = "inflection_templates.name"
SGJP_LEMMA_COLUMN = "lemma"
SGJP_LEMMA_SEPARATOR = ":"
SGJP_LEMMA_PARTS: tuple[str, ...] = ("lemma", "homonym")
SGJP_LEMMA_OPTIONAL: tuple[str, ...] = ("homonym",)
SPLIT_ID_COLUMNS_KEY = "split_id_columns"
SENSE_ID_SEPARATOR = "-"
_TWO_PARTS = 2
SENSE_ID_HASH_COLUMN = "senses.id.hash"
SENSE_ID_COLUMNS: tuple[str, ...] = (
    "senses.id.edition",
    "senses.id.word",
    "senses.id.lang",
    "senses.id.pos",
    SENSE_ID_HASH_COLUMN,
)
SENSE_ID_CONSTANTS: SourceRegistry[dict[str, str]] = SourceRegistry(
    "SENSE_ID_CONSTANTS",
    {
        "kaikki_enwiktionary": {
            "senses.id.edition": "en",
            "senses.id.lang": "pl",
        },
        "kaikki_plwiktionary": {
            "senses.id.edition": "pl",
            "senses.id.lang": "pl",
        },
    },
)
SPLIT_ID_SOURCES = frozenset(SENSE_ID_CONSTANTS)
INFLECTION_TEMPLATE_NAME_PARTS: tuple[str, ...] = (
    "inflection_templates.name.lang",
    "inflection_templates.name.kind",
    "inflection_templates.name.pos",
    "inflection_templates.name.gender",
    "inflection_templates.name.subtype",
)
INFLECTION_TEMPLATE_NAME_CONSTANTS: dict[str, str] = {
    "inflection_templates.name.lang": "pl",
    "inflection_templates.name.kind": "decl",
    "inflection_templates.name.pos": "noun",
}
INFLECTION_TEMPLATE_NAME_STORED: tuple[str, ...] = (
    "inflection_templates.name.gender",
    "inflection_templates.name.subtype",
)
INFLECTION_TEMPLATE_NAME_OPTIONAL: tuple[str, ...] = (
    "inflection_templates.name.subtype",
)

# Wiktextract sense IDs join 5 fields with "-"; the word and hash may
# contain hyphens, POS may contain underscores (e.g. adv_phrase), and
# collision hashes exceed 8 characters (e.g. ~TxGyYXK1).
_SENSE_ID_RE = re.compile(
    r"^([a-z]+)-(.+)-([a-z]+)-([a-z_]+)-([A-Za-z0-9~-]{8,})$"
)
# Kaikki EN noun inflection template names have 4 or 5 hyphen parts.
_INFLECTION_TEMPLATE_NAME_RE = re.compile(
    r"^([a-z]+)-([a-z]+)-([a-z]+)-([a-z]+)(?:-([a-z]+))?$"
)
# SGJP lemmas have an optional single-colon homonym suffix.
_SGJP_LEMMA_RE = re.compile(r"^([^:]+)(?::([^:]+))?$")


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
    """Physical storage and invariants for a hyphen-split column."""

    all_parts: tuple[str, ...]
    stored_parts: tuple[str, ...]
    constants: dict[str, str]
    derived: dict[str, DerivedIdPart]
    separator: str = SENSE_ID_SEPARATOR
    pattern: re.Pattern[str] = _SENSE_ID_RE
    optional_parts: tuple[str, ...] = ()
    json_encoded: bool = True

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
        if self.optional_parts:
            meta["optional_parts"] = list(self.optional_parts)
        if not self.json_encoded:
            meta["json_encoded"] = False
        return meta


def split_id_columns_for(
    source: str,
    columns: Sequence[str],
    *,
    mapped: Mapping[str, str] | None = None,
) -> dict[str, SplitIdSpec]:
    """Return ``{source_col: spec}`` rules for ``source``."""
    present = set(columns)
    specs: dict[str, SplitIdSpec] = {}
    if source in SPLIT_ID_SOURCES and SENSE_ID_COLUMN in present:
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
    if (
        source == "kaikki_enwiktionary"
        and INFLECTION_TEMPLATE_NAME_COLUMN in present
    ):
        specs[INFLECTION_TEMPLATE_NAME_COLUMN] = SplitIdSpec(
            all_parts=INFLECTION_TEMPLATE_NAME_PARTS,
            stored_parts=INFLECTION_TEMPLATE_NAME_STORED,
            constants=dict(INFLECTION_TEMPLATE_NAME_CONSTANTS),
            derived={},
            pattern=_INFLECTION_TEMPLATE_NAME_RE,
            optional_parts=INFLECTION_TEMPLATE_NAME_OPTIONAL,
        )
    if source == "sgjp" and SGJP_LEMMA_COLUMN in present:
        specs[SGJP_LEMMA_COLUMN] = SplitIdSpec(
            all_parts=SGJP_LEMMA_PARTS,
            stored_parts=SGJP_LEMMA_PARTS,
            constants={},
            derived={},
            separator=SGJP_LEMMA_SEPARATOR,
            pattern=_SGJP_LEMMA_RE,
            optional_parts=SGJP_LEMMA_OPTIONAL,
            json_encoded=False,
        )
    return specs


def _split_id_parts(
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


def split_sense_id_cell(cell: str) -> tuple[str, ...]:
    """Split a JSON-encoded ``senses.id`` cell into five JSON cells."""
    parts = _split_id_parts(cell, SENSE_ID_COLUMN, _SENSE_ID_RE)
    if parts is None:
        return ("",) * len(SENSE_ID_COLUMNS)
    return tuple(json_text(part) for part in parts)


def _split_plain_parts(
    cell: str, spec: SplitIdSpec, column: str
) -> tuple[str, ...] | None:
    """Split a non-JSON cell using fast partition when applicable."""
    if not cell:
        return None
    if (
        len(spec.all_parts) == _TWO_PARTS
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
        return (head, tail)
    match = spec.pattern.match(cell)
    if match is None:
        msg = f"Unexpected {column} format: {cell!r}"
        raise ValueError(msg)
    return tuple("" if part is None else str(part) for part in match.groups())


def _validate_id_invariants(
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


def _extract_stored_id_parts(
    cell: str, row: Mapping[str, str], spec: SplitIdSpec, column: str
) -> tuple[str, ...]:
    """Validate invariants and return stored cells for ``spec``."""
    parts = (
        _split_plain_parts(cell, spec, column)
        if not spec.json_encoded
        else _split_id_parts(cell, column, spec.pattern)
    )
    if parts is None:
        return ("",) * len(spec.stored_parts)
    if not spec.json_encoded and not spec.constants and not spec.derived:
        if spec.stored_parts == spec.all_parts:
            return parts
        by_plain = dict(zip(spec.all_parts, parts, strict=True))
        return tuple(by_plain[col] for col in spec.stored_parts)
    by_name = dict(zip(spec.all_parts, parts, strict=True))
    _validate_id_invariants(by_name, cell, row, spec)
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
                _extract_stored_id_parts(row.get(col, ""), row, spec, col)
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


def _restore_one_split_id(
    cells: dict[str, str], target: str, spec: Mapping[str, Any]
) -> None:
    """Recombine one split ID column into ``cells[target]``."""
    stored_cols = tuple(str(col) for col in spec["columns"])
    separator = str(spec.get("separator", SENSE_ID_SEPARATOR))
    json_encoded = bool(spec.get("json_encoded", True))
    all_parts = tuple(str(col) for col in spec.get("parts", stored_cols))
    constants: Mapping[str, str] = spec.get("constants", {})
    derived: Mapping[str, Mapping[str, Any]] = spec.get("derived", {})
    optional_raw = tuple(str(col) for col in spec.get("optional_parts", ()))
    if (
        not json_encoded
        and not constants
        and not derived
        and len(all_parts) == _TWO_PARTS
        and len(stored_cols) == _TWO_PARTS
        and optional_raw == (all_parts[1],)
    ):
        first = cells.pop(stored_cols[0], "")
        second = cells.pop(stored_cols[1], "")
        cells[target] = f"{first}{separator}{second}" if second else first
        return
    stored_values = {col: cells.pop(col, "") for col in stored_cols}
    if not any(stored_values.values()):
        cells[target] = ""
        return
    optional = frozenset(optional_raw)
    decoded: list[str] = []
    for part_col in all_parts:
        if part_col in stored_values:
            raw_part = stored_values[part_col]
            if not raw_part and part_col in optional:
                continue
            decoded.append(
                str(json.loads(raw_part)) if json_encoded else raw_part
            )
        elif part_col in constants:
            decoded.append(str(constants[part_col]))
        elif part_col in derived:
            decoded.append(_derive_part_value(cells, derived[part_col]))
        else:
            msg = f"Missing reconstruction rule for {part_col!r} in {target!r}"
            raise KeyError(msg)
    joined = separator.join(decoded)
    cells[target] = json_text(joined) if json_encoded else joined


def restore_split_id_cells(
    cells: dict[str, str], meta: Mapping[str, Any]
) -> None:
    """Recombine split ID columns in ``cells`` in place.

    Supports reduced metadata (``parts``, ``constants``, ``derived``),
    non-JSON splits (``json_encoded: false``), and legacy metadata.
    """
    for target, spec in meta.items():
        _restore_one_split_id(cells, target, spec)


def compile_split_id_restorer(
    meta: Mapping[str, Any],
) -> Callable[[dict[str, str]], None]:
    """Precompile a fast per-row restorer for ``split_id_columns``."""
    if len(meta) == 1:
        target, spec = next(iter(meta.items()))
        stored_cols = tuple(str(col) for col in spec["columns"])
        separator = str(spec.get("separator", SENSE_ID_SEPARATOR))
        json_encoded = bool(spec.get("json_encoded", True))
        all_parts = tuple(str(col) for col in spec.get("parts", stored_cols))
        constants = spec.get("constants", {})
        derived = spec.get("derived", {})
        optional_raw = tuple(
            str(col) for col in spec.get("optional_parts", ())
        )
        if (
            not json_encoded
            and not constants
            and not derived
            and len(all_parts) == _TWO_PARTS
            and len(stored_cols) == _TWO_PARTS
            and optional_raw == (all_parts[1],)
        ):
            first_col, second_col = stored_cols

            def _restore_plain_pair(cells: dict[str, str]) -> None:
                first = cells.pop(first_col, "")
                second = cells.pop(second_col, "")
                cells[target] = (
                    f"{first}{separator}{second}" if second else first
                )

            return _restore_plain_pair

    def _restore_all(cells: dict[str, str]) -> None:
        restore_split_id_cells(cells, meta)

    return _restore_all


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
