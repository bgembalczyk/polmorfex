"""Prediction and validation functions for derived head templates."""

import json
from typing import TYPE_CHECKING, Any, cast

from polmorfex.core.io import json_text
from polmorfex.pipeline.form_cleanup import ROW_KEY_COLUMNS
from polmorfex.pipeline.inflected_cleanup.constants import (
    DERIVED_HEAD_RULES,
    HEAD_ARGS2_OVERRIDES,
    LEMMA_HEAD_ARGS2,
    LEMMA_HEAD_COLUMNS,
    PARTICIPLE_ARG1_MAP,
    POS_HEAD_ARGS2_DEFAULTS,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from polmorfex.pipeline.inflected_cleanup.derived_head_rule import (
        DerivedHeadRule,
    )


def derived_head_rules_for(
    source: str, columns: Sequence[str]
) -> dict[str, DerivedHeadRule]:
    """Return ``{table_part: rule}`` derived-head rules for columns."""
    configured = DERIVED_HEAD_RULES.get(source, ())
    if not configured:
        return {}
    present = set(columns)
    result: dict[str, DerivedHeadRule] = {}
    for rule in configured:
        required = {*rule.columns, "pos", "senses.tags"}
        if rule.columns == LEMMA_HEAD_COLUMNS:
            required |= {"head_templates.name", "senses.form_of.word"}
        if rule.key_column not in ROW_KEY_COLUMNS:
            required.add(rule.key_column)
        if required <= present:
            result[rule.table_part] = rule
    return result


def predict_head_args2(
    pos: str,
    tags: Sequence[str],
    defaults: Mapping[str, str] | None = None,
    overrides: Mapping[str, Sequence[tuple[Sequence[str], str]]] | None = None,
) -> str:
    """Predict ``head_templates.args.2`` from ``(pos, senses.tags)``."""
    if defaults is None:
        defaults = POS_HEAD_ARGS2_DEFAULTS
    if overrides is None:
        overrides = HEAD_ARGS2_OVERRIDES
    for required, value in overrides.get(pos, ()):
        if set(required).issubset(tags):
            return value
    return defaults.get(pos, "")


def predict_lemma_head_args2(
    row: Mapping[str, str],
    lemma_defaults: Mapping[str, str],
    defaults: Mapping[str, str] | None = None,
    overrides: Mapping[str, Sequence[tuple[Sequence[str], str]]] | None = None,
) -> str:
    """Predict ``args.2`` of a record which keeps its template name."""
    name = row.get("head_templates.name", "")
    if not name or json.loads(name) != "head":
        return ""
    pos = str(json.loads(row["pos"]))
    lemma = row.get("senses.form_of.word", "")
    if lemma and json.loads(lemma):
        tags = cast("list[str]", json.loads(row["senses.tags"]))
        return predict_head_args2(pos, tags, defaults, overrides)
    return lemma_defaults.get(pos, "")


def extract_lemma_head_args2(
    row: Mapping[str, str],
) -> tuple[str | None, bool]:
    """Return ``(exception_cell, matched_prediction)`` for a lemma."""
    raw_args2 = row.get("head_templates.args.2", "")
    predicted = predict_lemma_head_args2(row, LEMMA_HEAD_ARGS2)
    if raw_args2 == (json_text(predicted) if predicted else ""):
        return None, True
    return raw_args2, False


def derive_head_name_and_arg1(
    args2: str,
    tags: Sequence[str],
    participles: Mapping[str, str] | None = None,
) -> tuple[str, str]:
    """Derive ``(head_templates.name, head_templates.args.1)``."""
    if args2:
        return "head", "pl"
    if participles is None:
        participles = PARTICIPLE_ARG1_MAP
    matches = [participles[tag] for tag in tags if tag in participles]
    if len(matches) != 1:
        msg = (
            f"Cannot derive pl-participle arg1 from senses.tags={list(tags)!r}"
        )
        raise ValueError(msg)
    return "pl-participle", matches[0]


def extract_inflected_head_templates(
    row: Mapping[str, str],
) -> tuple[str | None, bool]:
    """Validate B2 derivation and check if ``args.2`` is an exception.

    Returns ``(exception_cell, matched_prediction)``. When ``args.2``
    matches ``predict_head_args2``, returns ``(None, True)``;
    otherwise returns ``(raw_args2_cell, False)`` for the exceptions
    table.
    """
    pos = str(json.loads(row["pos"]))
    tags = cast("list[str]", json.loads(row["senses.tags"]))
    raw_args2 = row.get("head_templates.args.2", "")
    args2 = str(json.loads(raw_args2)) if raw_args2 else ""
    actual_name = str(json.loads(row["head_templates.name"]))
    actual_arg1 = str(json.loads(row["head_templates.args.1"]))
    expected_name, expected_arg1 = derive_head_name_and_arg1(args2, tags)
    if (actual_name, actual_arg1) != (expected_name, expected_arg1):
        msg = (
            "Unexpected inflected head_templates: "
            f"got ({actual_name!r}, {actual_arg1!r}), "
            f"expected ({expected_name!r}, {expected_arg1!r})"
        )
        raise ValueError(msg)
    predicted = predict_head_args2(pos, tags)
    if raw_args2 == (json_text(predicted) if predicted else ""):
        return None, True
    return raw_args2, False


def derived_head_summary(
    rule: DerivedHeadRule,
    matched_rows: int,
    exceptions_entry: dict[str, Any] | None,
) -> dict[str, Any]:
    """Build the ``derived_head_templates`` metadata dictionary."""
    entry: dict[str, Any] = {
        "columns": list(rule.columns),
        "key_column": rule.key_column,
        "matched_rows": matched_rows,
        "participle_arg1": dict(PARTICIPLE_ARG1_MAP),
        "pos_defaults": dict(POS_HEAD_ARGS2_DEFAULTS),
        "pos_tag_overrides": {
            pos: [
                {"tags": list(tags), "args2": value}
                for tags, value in overrides
            ]
            for pos, overrides in HEAD_ARGS2_OVERRIDES.items()
        },
    }
    if rule.columns == LEMMA_HEAD_COLUMNS:
        entry["lemma_pos_defaults"] = dict(LEMMA_HEAD_ARGS2)
    if exceptions_entry is not None:
        entry["exceptions_file"] = exceptions_entry
    return entry
