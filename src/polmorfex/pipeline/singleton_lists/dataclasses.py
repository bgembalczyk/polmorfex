"""Dataclasses for Stage 00b singleton-list unwrapping."""

import json
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ShapeConstantSpec:
    """Column sharing a template column's JSON list/null shape."""

    template_column: str
    leaf_value: str


@dataclass(frozen=True, slots=True)
class DerivedPrefixSpec:
    """Column derived from ``source.split(separator)[0]``."""

    source: str
    separator: str = ":"


@dataclass(frozen=True, slots=True)
class DerivedTemplateSpec:
    """Column equal to ``f"{prefix}{row[source]}"``."""

    source: str
    prefix: str


@dataclass(frozen=True, slots=True)
class CompactSenseIndexSpec:
    """Rule storing ``<N><suffix>`` sense indices as bare integers."""

    column: str = "senses.sense_index"
    default: str = "1.1"
    suffix: str = ".1"

    def compact_cell(self, cell: str) -> str:
        """Encode ``"1.1"`` as ``""`` and ``"<N>.1"`` as ``"<N>"``."""
        if not cell:
            return "-"
        if cell == "null":
            return cell
        value = json.loads(cell)
        if not isinstance(value, str) or not value.endswith(self.suffix):
            msg = f"Unexpected {self.column} value: {value!r}"
            raise ValueError(msg)
        if value == self.default:
            return ""
        stem = value.removesuffix(self.suffix)
        if not stem.isdigit():
            msg = f"Expected numeric prefix in {self.column}: {value!r}"
            raise ValueError(msg)
        return stem
