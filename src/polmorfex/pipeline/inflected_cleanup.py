"""Stage 00b normalization for Kaikki EN ``inflected_forms.tsv``.

Removes the redundant ``head_templates.{name,args.1,args.2}`` columns
from ``inflected_forms.tsv``:
- ``head_templates.args.2`` is predicted from ``(pos, senses.tags)``
  for >99.4% of rows; exceptions are stored keyed by ``senses.id`` in
  ``inflected_forms_head_args2_exceptions.tsv``.
- ``head_templates.name`` and ``head_templates.args.1`` are
  deterministically derived from ``head_templates.args.2`` and
  ``senses.tags`` (``head`` + ``pl`` when ``args.2`` is non-empty,
  otherwise ``pl-participle`` with participle type mapped from tags).
"""

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, cast

from polmorfex.core.io import json_text, read_tsv_batches_arrow, str_column
from polmorfex.core.source_registry import (
    SourceRegistry,
)
from polmorfex.pipeline.form_cleanup import (
    ROW_KEY_COLUMNS,
    resolve_dictionary_path,
)
from polmorfex.pipeline.sense_id import (
    SPLIT_ID_COLUMNS_KEY,
    key_read_columns,
    key_values_from_batch,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path

DERIVED_HEAD_TEMPLATES_KEY = "derived_head_templates"
HEAD_ARGS2_EXCEPTION_TABLE = "inflected_forms_head_args2_exceptions"
HEAD_ARGS2_EXCEPTION_COLUMNS: tuple[str, str] = (
    "inflected_row",
    "head_templates.args.2",
)
DERIVED_HEAD_COLUMNS: tuple[str, str, str] = (
    "head_templates.name",
    "head_templates.args.1",
    "head_templates.args.2",
)
PARTICIPLE_ARG1_MAP: dict[str, str] = {
    "active": "act",
    "anterior": "ant-adv",
    "contemporary": "cont-adv",
    "passive": "pass",
}
POS_HEAD_ARGS2_DEFAULTS: dict[str, str] = {
    "adj": "adjective form",
    "adv": "comparative adverb",
    "det": "determiner form",
    "name": "proper noun form",
    "noun": "noun form",
    "num": "numeral form",
    "pron": "pronoun form",
    "suffix": "suffix form",
    "verb": "verb form",
}
# Ordered overrides take precedence over the part-of-speech defaults.
HEAD_ARGS2_OVERRIDES: dict[str, tuple[tuple[tuple[str, ...], str], ...]] = {
    "adj": (
        (("comparative",), "comparative adjective"),
        (("superlative",), "superlative adjective"),
    ),
    "adv": ((("superlative",), "superlative adverb"),),
    "pron": ((("masculine", "personal", "plural"), "pronoun"),),
    "verb": (
        *((("participle", tag), "") for tag in PARTICIPLE_ARG1_MAP),
        (("participle", "adverbial"), "verb form"),
        (("participle",), "participle form"),
    ),
}


# A lemma keeps its name and args.1; args.2 follows from ``pos``.
LEMMA_HEAD_COLUMNS: tuple[str, ...] = ("head_templates.args.2",)
LEMMA_HEAD_ARGS2: dict[str, str] = {
    "intj": "interjection",
    "conj": "conjunction",
    "pron": "pronoun",
    "num": "numeral",
    "det": "determiner",
    **{
        pos: pos
        for pos in (
            "prefix",
            "suffix",
            "particle",
            "prep",
            "phrase",
            "proverb",
        )
    },
}


@dataclass(frozen=True, slots=True)
class DerivedHeadRule:
    """Rule omitting derivable ``head_templates.*`` on a split part."""

    table_part: str = "inflected_forms"
    exceptions_table: str = HEAD_ARGS2_EXCEPTION_TABLE
    key_column: str = "inflected_row"
    columns: tuple[str, ...] = DERIVED_HEAD_COLUMNS


DERIVED_HEAD_RULES: SourceRegistry[tuple[DerivedHeadRule, ...]] = (
    SourceRegistry(
        "DERIVED_HEAD_RULES",
        {},
    )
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


def derived_head_rule_for(
    source: str, columns: Sequence[str]
) -> DerivedHeadRule | None:
    """Return the first derived-head rule for ``source``, if any."""
    rules = derived_head_rules_for(source, columns)
    return next(iter(rules.values()), None)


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


class HeadTemplateRestorer:
    """Restore ``head_templates.{name,args.1,args.2}`` in Stage 00c."""

    def __init__(self, table_path: Path, summary: Mapping[str, Any]) -> None:
        """Load optional ``head_templates.args.2`` exceptions table."""
        meta: Mapping[str, Any] | None = summary.get(
            DERIVED_HEAD_TEMPLATES_KEY
        )
        self._active = meta is not None
        self._key_column = "senses.id"
        self._exceptions: dict[str, str] = {}
        self._defaults: Mapping[str, str] = POS_HEAD_ARGS2_DEFAULTS
        self._overrides: Mapping[str, Sequence[tuple[Sequence[str], str]]] = (
            HEAD_ARGS2_OVERRIDES
        )
        self._participles: Mapping[str, str] = PARTICIPLE_ARG1_MAP
        self._lemma_defaults: Mapping[str, str] | None = None
        if meta is None:
            return
        self._key_column = str(meta.get("key_column", "inflected_row"))
        self._lemma_defaults = meta.get("lemma_pos_defaults")
        self._defaults = meta.get("pos_defaults", POS_HEAD_ARGS2_DEFAULTS)
        self._participles = meta.get("participle_arg1", PARTICIPLE_ARG1_MAP)
        if "pos_tag_overrides" in meta:
            self._overrides = {
                pos: [(item["tags"], item["args2"]) for item in overrides]
                for pos, overrides in meta["pos_tag_overrides"].items()
            }
        exc_meta: Mapping[str, Any] | None = meta.get("exceptions_file")
        if exc_meta and exc_meta.get("path"):
            exc_path = resolve_dictionary_path(
                table_path, str(summary["path"]), str(exc_meta["path"])
            )
            key_meta = cast(
                "Mapping[str, Any] | None",
                exc_meta.get(SPLIT_ID_COLUMNS_KEY, {}).get(self._key_column),
            )
            cols = [
                *key_read_columns(self._key_column, key_meta),
                "head_templates.args.2",
            ]
            for batch in read_tsv_batches_arrow(exc_path, cols):
                keys = key_values_from_batch(batch, self._key_column, key_meta)
                vals = str_column(batch, "head_templates.args.2")
                self._exceptions.update(zip(keys, vals, strict=True))

    @property
    def active(self) -> bool:
        """Return whether derived head-template restoration applies."""
        return self._active

    def restore_into(
        self, cells: dict[str, str], row_num: int | None = None
    ) -> None:
        """Reconstruct ``head_templates.{args.2,name,args.1}``."""
        if not self._active:
            return
        pos = str(json.loads(cells["pos"]))
        tags = cast("list[str]", json.loads(cells["senses.tags"]))
        key = (
            str(row_num)
            if self._key_column in ROW_KEY_COLUMNS and row_num is not None
            else cells.get(self._key_column, "")
        )
        if self._lemma_defaults is not None:
            predicted = predict_lemma_head_args2(
                cells,
                self._lemma_defaults,
                self._defaults,
                self._overrides,
            )
            cells["head_templates.args.2"] = self._exceptions.get(
                key, json_text(predicted) if predicted else ""
            )
            return
        if key in self._exceptions:
            args2_cell = self._exceptions[key]
            args2_val = str(json.loads(args2_cell)) if args2_cell else ""
        else:
            args2_val = predict_head_args2(
                pos, tags, self._defaults, self._overrides
            )
            args2_cell = json_text(args2_val) if args2_val else ""
        head_name, arg1 = derive_head_name_and_arg1(
            args2_val, tags, self._participles
        )
        cells["head_templates.args.2"] = args2_cell
        cells["head_templates.name"] = json_text(head_name)
        cells["head_templates.args.1"] = json_text(arg1)
