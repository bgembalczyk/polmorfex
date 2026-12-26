"""Merger building etymology node trees for Stage 00b."""

import json
from itertools import groupby
from typing import TYPE_CHECKING, Any, cast

from polmorfex.core.io import (
    json_text,
    read_tsv_batches_arrow,
    read_tsv_header,
)
from polmorfex.pipeline.constants import DROPPED_COLUMNS_KEY
from polmorfex.pipeline.etymology_cleanup.constants import (
    _MERGE_ARG2,
    _MERGE_ARG3,
    ETYMOLOGY_NODE_DEFAULTS,
    ETYMOLOGY_NODE_JSON_COLUMNS,
    ETYMOLOGY_NODE_MODIFIER_COLUMNS,
    ETYMOLOGY_NODES_KEY,
    ETYMON_TEMPLATES,
)
from polmorfex.pipeline.form_cleanup import resolve_dictionary_path

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path


def _render_etymology_node(
    node: dict[str, str], children: list[dict[str, str]]
) -> str:
    """Render a node with its lexical modifiers and descendants."""
    lang, term = node["lang"], node["term"]
    head = f"{lang}:{term}" if lang else term
    if not head and node["relation"]:
        head = f":{node['relation']}"
    modifiers = [
        f"<{label}:{node.get(key, '')}>"
        for label, key in (("id", "sense_id"), ("alt", "alt"), ("t", "gloss"))
        if node.get(key, "")
    ]
    if node["uncertain"] == "true":
        modifiers.append("<unc>")
    for relation, group in groupby(
        children, key=lambda child: child["relation"]
    ):
        terms = "".join(f"<{child['rendered']}>" for child in group)
        modifiers.append(f"<ety:{relation}{terms}>")
    return head + "".join(modifiers)


def _set_template_arg(
    cells: dict[str, str],
    arg_num: int,
    template_idx: int,
    value: str,
) -> None:
    """Set ``etymology_templates.args.<arg_num>[template_idx]``."""
    column = f"etymology_templates.args.{arg_num}"
    cell = cells.get(column, "")
    if cell:
        values = cast("list[object]", json.loads(cell))
    else:
        names = cast(
            "list[object]", json.loads(cells["etymology_templates.name"])
        )
        values = [None] * len(names)
    values[template_idx] = value
    cells[column] = json_text(values)


class EtymologyNodeMerger:
    """Restore structured etymology modifiers for downstream readers."""

    def __init__(self, path: Path, summary: Mapping[str, Any]) -> None:
        """Load the node table referenced by the record summary."""
        self._rows: dict[int, list[dict[str, str]]] = {}
        if not (meta := summary.get(ETYMOLOGY_NODES_KEY)):
            return
        node_path = resolve_dictionary_path(
            path, str(summary["path"]), str(meta["path"])
        )
        defaults = {
            column: str(meta.get(f"default_{column}", cell)).lower()
            for column, cell in ETYMOLOGY_NODE_DEFAULTS.items()
        }
        json_cols = (
            *ETYMOLOGY_NODE_JSON_COLUMNS,
            *ETYMOLOGY_NODE_MODIFIER_COLUMNS,
        )
        dropped = meta.get(DROPPED_COLUMNS_KEY, {})
        header = [*read_tsv_header(node_path), *dropped]
        for batch in read_tsv_batches_arrow(node_path, header, dropped):
            for raw in cast("list[dict[str, str]]", batch.to_pylist()):
                row = {
                    key: json.loads(value)
                    if key in json_cols and value
                    else value
                    for key, value in raw.items()
                }
                for column, cell in defaults.items():
                    row.setdefault(column, cell)
                self._rows.setdefault(int(row["record_row"]), []).append(row)

    def etymon_name(self, position: int) -> str:
        """Return the name of the first template if it is ``ety``."""
        return next(
            (
                str(node["template_name"])
                for node in self._rows.get(position, ())
                if node["template_index"] == "0"
                and node["template_name"] in ETYMON_TEMPLATES
            ),
            "",
        )

    @property
    def active(self) -> bool:
        """Return whether the record table has structured etymology."""
        return bool(self._rows)

    def merge_into(self, position: int, cells: dict[str, str]) -> None:
        """Rebuild cleaned argument syntax from trees at this row."""
        nodes = self._rows.get(position, ())
        for (template, arg), group in groupby(
            nodes, key=lambda item: (item["template_index"], item["arg_index"])
        ):
            parents: dict[str, list[dict[str, str]]] = {}
            root = ""
            root_node: dict[str, str] | None = None
            for node in reversed(list(group)):
                children = list(reversed(parents.get(node["node_id"], [])))
                rendered = _render_etymology_node(node, children)
                if parent := node["parent_node_id"]:
                    parents.setdefault(parent, []).append(
                        {**node, "rendered": rendered}
                    )
                else:
                    root = rendered
                    root_node = node
            tmpl_idx = int(template)
            arg_num = int(arg)
            if (
                arg_num == _MERGE_ARG3
                and root_node is not None
                and root_node["relation"]
                and (root_node["lang"] or root_node["term"])
            ):
                _set_template_arg(
                    cells, _MERGE_ARG2, tmpl_idx, f":{root_node['relation']}"
                )
            _set_template_arg(cells, arg_num, tmpl_idx, root)
