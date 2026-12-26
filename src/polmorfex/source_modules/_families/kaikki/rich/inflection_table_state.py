"""Inflection-table header state while scanning Kaikki forms."""

import json
from dataclasses import dataclass
from typing import Any

from polmorfex.readers.base.entry import Feature, Template
from polmorfex.source_modules._families.kaikki.constants import (
    KAIKKI_INFLECTION,
)


@dataclass(slots=True)
class InflectionTableState:
    """Active inflection-table header while scanning Kaikki forms."""

    table_id: int = 0
    source: str = ""
    table_tags: str = ""
    template: str = ""
    table_class: str = ""
    sense_index: str = ""
    form_index: int = 0
    has_header: bool = False

    def flush(self, templates: list[Template]) -> None:
        """Emit the current table header as a ``Template`` record."""
        if not self.has_header:
            return
        payload: dict[str, Any] = {"table_id": self.table_id}
        if self.source:
            payload["source"] = self.source
        if self.table_tags:
            payload["table_tags"] = self.table_tags
        if self.table_class:
            payload["class"] = self.table_class
        if self.sense_index:
            payload["sense_index"] = self.sense_index
        templates.append(
            Template(
                "inflection_table",
                self.template or self.table_tags,
                json.dumps(payload, ensure_ascii=False, sort_keys=True),
            )
        )
        self.has_header = False

    def consume_meta(
        self, form: dict[str, Any], templates: list[Template]
    ) -> None:
        """Update table header state from a table-metadata row."""
        tags = set(form.get("tags", ()))
        written = str(form.get("form", "")).strip()
        src = str(form.get("source") or "")
        sense = str(form.get("sense_index") or "")
        if "table-tags" in tags:
            self.flush(templates)
            self.table_id += 1
            self.source = src
            self.table_tags = written
            self.template = ""
            self.table_class = ""
            self.sense_index = sense
            self.form_index = 0
            self.has_header = True
        elif "inflection-template" in tags:
            if not self.has_header or self.template:
                self.flush(templates)
                self.table_id += 1
                self.source = src
                self.table_tags = ""
                self.table_class = ""
                self.sense_index = sense
                self.form_index = 0
                self.has_header = True
            self.template = written
            if src and not self.source:
                self.source = src
            if sense and not self.sense_index:
                self.sense_index = sense
        elif "class" in tags:
            if not self.has_header:
                self.table_id += 1
                self.source = src
                self.form_index = 0
                self.has_header = True
            self.table_class = written

    def features_for(self, form: dict[str, Any]) -> list[Feature]:
        """Return table-membership features for a form row."""
        if not self.table_id or form.get("source") not in KAIKKI_INFLECTION:
            return []
        self.form_index += 1
        feats = [
            Feature("table_id", str(self.table_id)),
            Feature("table_index", str(self.form_index)),
        ]
        if self.template:
            feats.append(Feature("table_template", self.template))
        if self.table_tags:
            feats.append(Feature("table_tags", self.table_tags))
        if self.table_class:
            feats.append(Feature("table_class", self.table_class))
        return feats
