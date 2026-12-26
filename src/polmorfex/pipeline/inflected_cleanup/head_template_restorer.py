"""Restorer of ``head_templates`` columns in Stage 00c."""

import json
from typing import TYPE_CHECKING, Any, cast

from polmorfex.core.io import (
    json_text,
    read_tsv_batches_arrow,
    str_column,
)
from polmorfex.pipeline.form_cleanup import (
    ROW_KEY_COLUMNS,
    resolve_dictionary_path,
)
from polmorfex.pipeline.inflected_cleanup.constants import (
    DERIVED_HEAD_TEMPLATES_KEY,
    HEAD_ARGS2_OVERRIDES,
    PARTICIPLE_ARG1_MAP,
    POS_HEAD_ARGS2_DEFAULTS,
)
from polmorfex.pipeline.inflected_cleanup.functions import (
    derive_head_name_and_arg1,
    predict_head_args2,
    predict_lemma_head_args2,
)
from polmorfex.pipeline.sense_id import (
    SPLIT_ID_COLUMNS_KEY,
    key_read_columns,
    key_values_from_batch,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path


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
