"""Dictionary columns and their interned sidecar tables."""

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from polmorfex.core.io import (
    json_text,
)
from polmorfex.pipeline.constants import TSV_SUFFIX
from polmorfex.pipeline.form_cleanup import (
    DictionaryColumnSpec,
    deduplicate_slot_tags,
    strip_implicit_tag,
)
from polmorfex.pipeline.source_words.table_tsv_writer import TableTsvWriter

if TYPE_CHECKING:
    from contextlib import ExitStack
    from pathlib import Path

    from polmorfex.pipeline.source_words.table_writers.column_layout import (
        ColumnLayout,
    )
    from polmorfex.pipeline.source_words.table_writers.table_files import (
        TableFiles,
    )


@dataclass(slots=True)
class Dictionaries:
    """Dictionary columns with their own interned sidecar tables."""

    files: TableFiles
    layout: ColumnLayout
    dict_writers: dict[tuple[str, str], TableTsvWriter] = field(
        default_factory=dict
    )
    dict_ids: dict[tuple[str, str], dict[str, str]] = field(
        default_factory=dict
    )

    @staticmethod
    def dict_key(part: str, spec: DictionaryColumnSpec) -> tuple[str, str]:
        """Return writer/ID map key for ``spec`` in ``part``."""
        if spec.share_with_splits:
            return "", spec.column
        return part, spec.column

    def intern_dict_value(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        spec: DictionaryColumnSpec,
        encoded_val: str,
    ) -> str:
        """Return or assign a deterministic ID for ``encoded_val``."""
        part, active_target = location
        key = self.dict_key(part, spec)
        mapping = self.dict_ids.setdefault(key, {})
        item_id = mapping.get(encoded_val)
        if item_id is not None:
            return item_id
        item_id = str(len(mapping) + 1)
        mapping[encoded_val] = item_id
        if key not in self.dict_writers:
            dict_target = active_target.with_name(
                f"{spec.table_name}{TSV_SUFFIX}"
            )
            self.dict_writers[key] = TableTsvWriter.open(
                stack, dict_target, [spec.key_column, *spec.stored_columns]
            )
        dict_writer = self.dict_writers[key]
        cells = (
            tuple(json_text(part) for part in json.loads(encoded_val))
            if spec.split_into
            else (encoded_val,)
        )
        values = (item_id, *cells)
        dict_writer.write_public(
            values,
            self.files.public_row(dict_writer, values),
            sampled=True,
            key=item_id,
        )
        return item_id

    def encode_dictionaries(
        self,
        stack: ExitStack,
        part: str,
        active_target: Path,
        row: dict[str, str],
        part_cols: set[str],
    ) -> dict[str, str]:
        """Replace dictionary-encoded cells with stable IDs."""
        updated = dict(row)
        location = (part, active_target)
        for spec in self.layout.dict_specs_for(part):
            if spec.column not in part_cols:
                continue
            val = updated.get(spec.column, "")
            if not val:
                continue
            if spec.element_wise:
                items = json.loads(val)
                ids = [
                    int(
                        self.intern_dict_value(
                            stack, location, spec, json_text(item)
                        )
                    )
                    for item in items
                ]
                if spec.sort_element_ids:
                    ids.sort()
                updated[spec.column] = json_text(ids)
            else:
                encoded = val
                if spec.dedup_slot_tags:
                    encoded, _ = deduplicate_slot_tags(encoded)
                if spec.implicit_tag:
                    encoded = strip_implicit_tag(
                        encoded,
                        spec.implicit_tag,
                        sorted_list=spec.sorted_list,
                    )
                updated[spec.column] = self.intern_dict_value(
                    stack, location, spec, encoded
                )
        return updated
