"""Etymology argument cleanup and tree extraction for Stage 00b.

Cleans Wiktionary ``etymology_templates.args.{1,2,3}`` values in
``kaikki_enwiktionary``:
- strips HTML tags via stdlib ``html.parser.HTMLParser``,
- removes bibliographic ``<ref:...>`` modifiers (HTML and technical
  ``<TEMPLATE(...)>`` / ``<URL(...)>`` representations),
- unwraps ``<LINK(['...']){} >`` list reprs safely via ``ast``,
- parses Wiktionary ``lang:term<id:...><alt:...><t:...><unc><ety:...>``
  syntax into structured ``EtymologyNode`` trees for
  ``etymology_nodes.tsv``,
- raises ``EtymologyParseError`` on unparsable values so the row can
  be deferred cleanly to ``deferred/``.
"""

import ast
import json
import re
from dataclasses import dataclass, replace
from html.parser import HTMLParser
from itertools import groupby
from typing import TYPE_CHECKING, Any, cast, override

from polmorfex.core.io import (
    json_text,
    read_tsv_batches_arrow,
    read_tsv_header,
    str_column,
)
from polmorfex.core.source_registry import (
    SourceRegistry,
    SourceSet,
)
from polmorfex.pipeline.constants import DROPPED_COLUMNS_KEY
from polmorfex.pipeline.form_cleanup import resolve_dictionary_path

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path

ETYMOLOGY_NODES_KEY = "etymology_nodes_file"
ETYMOLOGY_LINKS_KEY = "etymology_links_file"
DEFERRED_LINKS_KEY = "deferred_etymology_links_file"
LINK_WITHOUT_LANGUAGE_REASON = "link_without_language"
RECONSTRUCTION_PREFIX = "Reconstruction:"
UNPARSABLE_ETYMOLOGY_REASON = "unparsable_etymology_arg"
ETYMOLOGY_NODE_MODIFIER_REASON = "etymology_node_modifier"
ETYMOLOGY_NODE_MODIFIER_COLUMNS: tuple[str, ...] = (
    "sense_id",
    "alt",
    "gloss",
)
ETYMOLOGY_CLEANUP_SOURCES: SourceSet = SourceSet(
    "ETYMOLOGY_CLEANUP_SOURCES", set()
)
# ``(word, display)`` of the links to linguistic terms of a source.
GLOSSARY_LINKS: SourceRegistry[frozenset[tuple[str, str]]] = SourceRegistry(
    "GLOSSARY_LINKS", {}
)
ETYMON_TEMPLATES = frozenset({"ety", "etymon"})
ETYMOLOGY_ARG_COLUMNS: tuple[str, ...] = (
    "etymology_templates.args.1",
    "etymology_templates.args.2",
    "etymology_templates.args.3",
)
ETYMOLOGY_NODE_COLUMNS: tuple[str, ...] = (
    "record_row",
    "template_index",
    "template_name",
    "arg_index",
    "node_id",
    "parent_node_id",
    "relation",
    "lang",
    "term",
    "uncertain",
)
ETYMOLOGY_NODE_JSON_COLUMNS: tuple[str, ...] = (
    "template_name",
    "relation",
    "lang",
    "term",
)
ETYMOLOGY_LINK_COLUMNS: tuple[str, ...] = (
    "record_row",
    "link_index",
    "display",
    "target_page",
    "lang",
    "sense",
)
ETYMOLOGY_LINK_JSON_COLUMNS: tuple[str, ...] = (
    "display",
    "target_page",
    "lang",
    "sense",
)
# A deferred link keeps its anchor whole.
DEFERRED_LINK_COLUMNS: tuple[str, ...] = (
    "record_row",
    "link_index",
    "display",
    "target_page",
    "anchor",
)
DEFERRED_LINK_JSON_COLUMNS: tuple[str, ...] = (
    "display",
    "target_page",
    "anchor",
)
_ANCHOR_SEPARATOR = ":_"
# Node columns left out of the table while they hold these cells.
ETYMOLOGY_NODE_DEFAULTS: dict[str, str] = {
    "template_index": "0",
    "arg_index": "3",
    "uncertain": "false",
}
_MERGE_ARG2 = 2
_MERGE_ARG3 = 3

_LANG_PREFIX_RE = re.compile(r"^(?P<lang>[A-Za-z][A-Za-z0-9-]*):(?P<rest>.+)$")
_HTML_TAG_RE = re.compile(r"</?[A-Za-z][A-Za-z0-9]*(?:\s+[^>]*)?>")
_KNOWN_MOD_RE = re.compile(r"<(?:id|alt|t|ety):|<unc>")
_RAW_OBJ_RE = re.compile(r"<(?:TEMPLATE|LINK|URL)\(")
_WHITESPACE_RE = re.compile(r"\s+")


class EtymologyParseError(ValueError):
    """Raised when an etymology argument cannot be reliably parsed."""


class _HtmlTextStripper(HTMLParser):
    """Extract plain text from HTML fragments via stdlib HTMLParser."""

    def __init__(self) -> None:
        super().__init__()
        self._parts: list[str] = []

    @override
    def handle_data(self, data: str) -> None:
        self._parts.append(data)

    def text(self) -> str:
        """Return joined plain text."""
        return "".join(self._parts)


@dataclass(frozen=True, slots=True)
class EtymologyNode:
    """One structured node in an extracted etymology tree."""

    template_index: int
    template_name: str
    arg_index: int
    node_id: int
    parent_node_id: int | None
    relation: str
    lang: str
    term: str
    sense_id: str
    alt: str
    gloss: str
    uncertain: bool

    def to_cells(self, record_row: int) -> tuple[str, ...]:
        """Format this node as a TSV row tuple."""
        return (
            str(record_row),
            str(self.template_index),
            json_text(self.template_name),
            str(self.arg_index),
            str(self.node_id),
            str(self.parent_node_id)
            if self.parent_node_id is not None
            else "",
            json_text(self.relation) if self.relation else "",
            json_text(self.lang) if self.lang else "",
            json_text(self.term) if self.term else "",
            "true" if self.uncertain else "false",
        )


def deferred_etymology_modifier_columns(
    nodes: Sequence[EtymologyNode],
) -> tuple[str, ...]:
    """Return populated ``sense_id``/``alt``/``gloss`` modifier cols."""
    return tuple(
        f"etymology_nodes.{col}"
        for col in ETYMOLOGY_NODE_MODIFIER_COLUMNS
        if any(getattr(node, col) for node in nodes)
    )


def _strip_html(text: str) -> str:
    """Strip HTML tags from ``text`` using stdlib ``HTMLParser``."""
    stripper = _HtmlTextStripper()
    stripper.feed(text)
    stripper.close()
    return _WHITESPACE_RE.sub(" ", stripper.text()).strip()


def _find_matching_angle(text: str, start: int) -> int:
    """Return index of ``>`` balancing ``<`` at ``start``, or -1."""
    depth = 0
    for idx in range(start, len(text)):
        ch = text[idx]
        if ch == "<":
            depth += 1
        elif ch == ">":
            depth -= 1
            if depth == 0:
                return idx
    return -1


def _extract_link_text(token: str) -> str:
    """Extract display text from ``<LINK(['...']){} >``."""
    prefix = "<LINK("
    if not token.startswith(prefix):
        msg = f"Expected LINK token, got {token!r}"
        raise EtymologyParseError(msg)
    # Locate the first Python list literal inside LINK([...]).
    l_start = token.find("[", len(prefix))
    l_end = token.find("]", l_start)
    if l_start == -1 or l_end == -1:
        msg = f"Malformed LINK token: {token!r}"
        raise EtymologyParseError(msg)
    try:
        items = ast.literal_eval(token[l_start : l_end + 1])
    except (SyntaxError, ValueError) as exc:
        msg = f"Unparsable LINK literal: {token!r}"
        raise EtymologyParseError(msg) from exc
    if not isinstance(items, list) or not items:
        msg = f"Empty LINK literal: {token!r}"
        raise EtymologyParseError(msg)
    return str(items[-1])


def _decode_list_token(inner: str, pos: int, raw: str) -> tuple[str, int]:
    """Decode one element of a wiktextract Python-list repr."""
    ch = inner[pos]
    if ch in {"'", '"'}:
        end = _scan_python_string(inner, pos)
        try:
            val = ast.literal_eval(inner[pos:end])
        except (SyntaxError, ValueError) as exc:
            msg = f"Unparsable string token in {raw!r}"
            raise EtymologyParseError(msg) from exc
        return str(val), end
    if ch == "<":
        end = _find_matching_angle(inner, pos)
        if end == -1:
            msg = f"Unclosed object token in {raw!r}"
            raise EtymologyParseError(msg)
        token = inner[pos : end + 1]
        if token.startswith("<LINK("):
            return _extract_link_text(token), end + 1
        if token.startswith(("<TEMPLATE(", "<URL(")):
            return "", end + 1
        msg = f"Unsupported object token {token!r}"
        raise EtymologyParseError(msg)
    msg = f"Unexpected character {ch!r} in list repr {raw!r}"
    raise EtymologyParseError(msg)


def _decode_wiktextract_list(raw: str) -> str:
    """Decode wiktextract list repr containing TEMPLATE/LINK/URL."""
    if not (raw.startswith("[") and raw.endswith("]")):
        return raw
    if not _RAW_OBJ_RE.search(raw):
        return raw
    inner = raw[1:-1]
    parts: list[str] = []
    pos = 0
    length = len(inner)
    while pos < length:
        while pos < length and inner[pos] in " ,\t\n":
            pos += 1
        if pos >= length:
            break
        piece, pos = _decode_list_token(inner, pos, raw)
        parts.append(piece)
    return "".join(parts)


def _scan_python_string(text: str, start: int) -> int:
    """Return index after a quoted Python string at ``start``."""
    quote = text[start]
    idx = start + 1
    while idx < len(text):
        ch = text[idx]
        if ch == "\\":
            idx += 2
            continue
        if ch == quote:
            return idx + 1
        idx += 1
    msg = f"Unterminated string literal in {text!r}"
    raise EtymologyParseError(msg)


def _strip_ref_modifiers(text: str) -> str:
    """Remove all balanced ``<ref:...>`` bibliographic blocks."""
    out: list[str] = []
    pos = 0
    while True:
        idx = text.find("<ref:", pos)
        if idx == -1:
            out.append(text[pos:])
            return "".join(out)
        out.append(text[pos:idx])
        end = _find_matching_angle(text, idx)
        if end == -1:
            msg = f"Unclosed <ref:...> modifier in {text!r}"
            raise EtymologyParseError(msg)
        pos = end + 1


def _split_top_modifiers(expr: str) -> tuple[str, list[str]]:
    """Split ``head<mod1><mod2>`` into ``(head, [mod1, mod2])``."""
    first = expr.find("<")
    if first == -1:
        if ">" in expr:
            msg = f"Unmatched '>' in {expr!r}"
            raise EtymologyParseError(msg)
        return expr.strip(), []
    head = expr[:first].strip()
    mods: list[str] = []
    pos = first
    while pos < len(expr):
        if expr[pos].isspace():
            pos += 1
            continue
        if expr[pos] != "<":
            msg = f"Unexpected trailing text in {expr!r} at {pos}"
            raise EtymologyParseError(msg)
        end = _find_matching_angle(expr, pos)
        if end == -1:
            msg = f"Unclosed '<' in {expr!r} at {pos}"
            raise EtymologyParseError(msg)
        mods.append(expr[pos + 1 : end])
        pos = end + 1
    return head, mods


def _parse_head(head: str) -> tuple[str, str, str]:
    """Split ``head`` into ``(relation, lang, term)``."""
    if head.startswith(":"):
        return head[1:].strip(), "", ""
    match = _LANG_PREFIX_RE.match(head)
    if match:
        return "", match.group("lang"), match.group("rest").strip()
    return "", "", head


def _parse_node_recursive(
    expr: str,
    ctx: tuple[int, str, int],
    parent_id: int | None,
    edge_relation: str,
    nodes: list[EtymologyNode],
) -> str:
    """Recursively parse one etymology expression into ``nodes``."""
    head, mods = _split_top_modifiers(expr)
    head_rel, lang, term = _parse_head(head)
    relation = edge_relation or head_rel
    sense_id = ""
    alt = ""
    gloss = ""
    uncertain = False
    nested_ety: list[tuple[str, list[str]]] = []

    for mod in mods:
        if mod == "unc":
            uncertain = True
        elif mod.startswith("id:"):
            sense_id = mod[3:].strip()
        elif mod.startswith("alt:"):
            alt = mod[4:].strip()
        elif mod.startswith("t:"):
            gloss = mod[2:].strip()
        elif mod.startswith("ety:"):
            sub_rel, children = _split_top_modifiers(mod[4:].strip())
            if not sub_rel or not children:
                msg = f"Malformed <ety:...> modifier in {expr!r}"
                raise EtymologyParseError(msg)
            nested_ety.append((sub_rel, children))
        else:
            msg = f"Unsupported etymology modifier <{mod}> in {expr!r}"
            raise EtymologyParseError(msg)

    node_id = len(nodes) + 1
    tmpl_idx, tmpl_name, arg_idx = ctx
    nodes.append(
        EtymologyNode(
            template_index=tmpl_idx,
            template_name=tmpl_name,
            arg_index=arg_idx,
            node_id=node_id,
            parent_node_id=parent_id,
            relation=relation,
            lang=lang,
            term=term,
            sense_id=sense_id,
            alt=alt,
            gloss=gloss,
            uncertain=uncertain,
        )
    )
    for sub_rel, children in nested_ety:
        for child_expr in children:
            _parse_node_recursive(child_expr, ctx, node_id, sub_rel, nodes)
    return head


def clean_etymology_arg(
    raw: str,
    *,
    template_index: int,
    template_name: str,
    arg_index: int,
) -> tuple[str, list[EtymologyNode]]:
    """Clean one etymology template argument and extract tree nodes."""
    had_raw_obj = bool(_RAW_OBJ_RE.search(raw))
    text = _decode_wiktextract_list(raw)
    text = _strip_ref_modifiers(text)
    if _RAW_OBJ_RE.search(text):
        msg = f"Unresolved template/link object outside <ref>: {raw!r}"
        raise EtymologyParseError(msg)
    if had_raw_obj and "<ref:" not in raw and "<LINK(" not in raw:
        msg = f"Unparsable technical object outside <ref>: {raw!r}"
        raise EtymologyParseError(msg)

    # Plain HTML fragments (e.g. ``English <i ...>full</i>`` in ``af``).
    if (
        template_name not in ETYMON_TEMPLATES
        and _HTML_TAG_RE.search(text)
        and not _KNOWN_MOD_RE.search(text)
    ):
        cleaned = _strip_html(text)
        if "<" in cleaned or ">" in cleaned:
            msg = f"Leftover angle brackets after HTML strip: {raw!r}"
            raise EtymologyParseError(msg)
        return cleaned, []

    text = _WHITESPACE_RE.sub(" ", text).strip()
    is_structured = (
        template_name in ETYMON_TEMPLATES and arg_index > 1
    ) or bool(_KNOWN_MOD_RE.search(text))
    if not is_structured:
        if "<" in text or ">" in text:
            msg = f"Unexpected markup in etymology arg: {raw!r}"
            raise EtymologyParseError(msg)
        return text, []

    nodes: list[EtymologyNode] = []
    cleaned_head = _parse_node_recursive(
        text,
        (template_index, template_name, arg_index),
        None,
        "",
        nodes,
    )
    return cleaned_head, nodes


def _dedup_cleaned_templates(
    row: Mapping[str, str],
    names: list[object],
    present_cols: list[str],
    cleaned_cols: dict[str, list[object]],
    nodes_by_tmpl: list[list[EtymologyNode]],
) -> tuple[dict[str, str], tuple[EtymologyNode, ...]]:
    """Deduplicate identical cleaned templates and reindex nodes."""
    seen: set[tuple[str, tuple[EtymologyNode, ...]]] = set()
    kept_indices: list[int] = []
    for idx in range(len(names)):
        sig = (
            json_text(
                [names[idx], *(cleaned_cols[c][idx] for c in present_cols)]
            ),
            tuple(
                replace(node, template_index=0) for node in nodes_by_tmpl[idx]
            ),
        )
        if sig not in seen:
            seen.add(sig)
            kept_indices.append(idx)

    updated = dict(row)
    updated["etymology_templates.name"] = json_text(
        [names[i] for i in kept_indices]
    )
    for col in present_cols:
        if row.get(col):
            updated[col] = json_text(
                [cleaned_cols[col][i] for i in kept_indices]
            )
    reindexed: list[EtymologyNode] = []
    for new_idx, old_idx in enumerate(kept_indices):
        tmpl_nodes = [
            replace(node, template_index=new_idx)
            for node in nodes_by_tmpl[old_idx]
        ]
        reindexed.extend(_merge_arg2_relation_into_arg3(tmpl_nodes))
    return updated, tuple(reindexed)


def _merge_arg2_relation_into_arg3(
    nodes: list[EtymologyNode],
) -> list[EtymologyNode]:
    """Fold a pure ``:relation`` arg-2 root into the arg-3 root node."""
    arg2_roots = [
        n
        for n in nodes
        if n.arg_index == _MERGE_ARG2 and n.parent_node_id is None
    ]
    arg3_roots = [
        n
        for n in nodes
        if n.arg_index == _MERGE_ARG3 and n.parent_node_id is None
    ]
    if len(arg2_roots) != 1 or len(arg3_roots) != 1:
        return nodes
    rel_node = arg2_roots[0]
    has_arg2_child = any(
        n.arg_index == _MERGE_ARG2 and n.parent_node_id == rel_node.node_id
        for n in nodes
    )
    if (
        has_arg2_child
        or not rel_node.relation
        or rel_node.lang
        or rel_node.term
        or rel_node.sense_id
        or rel_node.alt
        or rel_node.gloss
        or rel_node.uncertain
    ):
        return nodes
    arg3_root = arg3_roots[0]
    if arg3_root.relation:
        return nodes
    merged: list[EtymologyNode] = []
    for node in nodes:
        if node is rel_node:
            continue
        if node is arg3_root:
            merged.append(replace(node, relation=rel_node.relation))
        else:
            merged.append(node)
    return merged


def strip_ety_template_args(row: Mapping[str, str]) -> dict[str, str]:
    """Null out ``ety``/``etymon`` args.{2,3} stored in nodes TSV."""
    name_cell = row.get("etymology_templates.name", "")
    if not name_cell:
        return dict(row)
    names = json.loads(name_cell)
    if not isinstance(names, list):
        return dict(row)
    ety_indices = {
        idx for idx, name in enumerate(names) if name in ETYMON_TEMPLATES
    }
    if not ety_indices:
        return dict(row)
    updated = dict(row)
    for col in ("etymology_templates.args.2", "etymology_templates.args.3"):
        cell = updated.get(col, "")
        if not cell:
            continue
        items = json.loads(cell)
        if not isinstance(items, list):
            continue
        for idx in ety_indices:
            if idx < len(items):
                items[idx] = None
        updated[col] = (
            "" if all(item is None for item in items) else json_text(items)
        )
    return updated


def strip_tsv_column(path: Path, column_name: str) -> None:
    """Rewrite TSV ``path`` dropping ``column_name`` if present."""
    if not path.is_file():
        return
    with path.open(encoding="utf-8") as handle:
        lines = handle.readlines()
    if not lines:
        return
    header = lines[0].rstrip("\n").split("\t")
    if column_name not in header:
        return
    drop_idx = header.index(column_name)
    out_lines: list[str] = []
    for line in lines:
        parts = line.rstrip("\n").split("\t")
        del parts[drop_idx]
        out_lines.append("\t".join(parts) + "\n")
    path.write_text("".join(out_lines), encoding="utf-8")


def _clean_single_template(
    tmpl_idx: int,
    tname: str,
    present_cols: list[str],
    decoded_cols: dict[str, list[object]],
) -> tuple[dict[str, object], list[EtymologyNode], list[str]]:
    """Clean all argument columns of one template index."""
    cleaned_vals: dict[str, object] = {}
    tmpl_nodes: list[EtymologyNode] = []
    bad_cols: list[str] = []
    for col in present_cols:
        arg_idx = int(col.rsplit(".", 1)[1])
        val = decoded_cols[col][tmpl_idx]
        if not isinstance(val, str) or not val:
            cleaned_vals[col] = val
            continue
        try:
            cleaned_val, arg_nodes = clean_etymology_arg(
                val,
                template_index=tmpl_idx,
                template_name=tname,
                arg_index=arg_idx,
            )
        except EtymologyParseError:
            bad_cols.append(col)
            continue
        cleaned_vals[col] = cleaned_val
        tmpl_nodes.extend(arg_nodes)
    return cleaned_vals, tmpl_nodes, bad_cols


def clean_etymology_row(
    row: Mapping[str, str],
) -> tuple[dict[str, str], tuple[EtymologyNode, ...], tuple[str, ...]]:
    """Clean ``etymology_templates.args.{1,2,3}`` in one row.

    Returns ``(updated_row, extracted_nodes, bad_columns)``. When
    ``bad_columns`` is non-empty, ``updated_row`` is unchanged so the
    row can be deferred with its original source values.
    """
    name_cell = row.get("etymology_templates.name", "")
    if not name_cell:
        return dict(row), (), ()
    names = json.loads(name_cell)
    if not isinstance(names, list):
        return dict(row), (), ()

    present_cols = [c for c in ETYMOLOGY_ARG_COLUMNS if c in row]
    decoded_cols: dict[str, list[object]] = {
        col: json.loads(row[col]) if row.get(col) else [None] * len(names)
        for col in present_cols
    }
    cleaned_cols: dict[str, list[object]] = {
        col: list(vals) for col, vals in decoded_cols.items()
    }
    nodes_by_tmpl: list[list[EtymologyNode]] = []
    bad_cols: list[str] = []

    for tmpl_idx, tmpl_name in enumerate(names):
        vals, tmpl_nodes, errs = _clean_single_template(
            tmpl_idx, str(tmpl_name or ""), present_cols, decoded_cols
        )
        nodes_by_tmpl.append(tmpl_nodes)
        for col, val in vals.items():
            cleaned_cols[col][tmpl_idx] = val
        for col in errs:
            if col not in bad_cols:
                bad_cols.append(col)

    if bad_cols:
        return dict(row), (), tuple(bad_cols)
    updated, reindexed = _dedup_cleaned_templates(
        row, names, present_cols, cleaned_cols, nodes_by_tmpl
    )
    return updated, reindexed, ()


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


def _default_link_page(display: str, lang: str) -> str:
    """Return the page which a link with ``display`` usually names."""
    if display.startswith("*"):
        return f"{RECONSTRUCTION_PREFIX}{lang}/{display[1:]}"
    return display


def _link_anchor(page: str, lang: str, sense: str) -> str:
    """Join ``lang`` and ``sense`` back into the anchor of ``page``."""
    if not sense and page.startswith(RECONSTRUCTION_PREFIX):
        return ""
    parts = [lang, sense] if sense else [lang]
    return _ANCHOR_SEPARATOR.join(part.replace(" ", "_") for part in parts)


@dataclass(frozen=True, slots=True)
class EtymologyLinkRow:
    """One relational row extracted from ``etymology_links``."""

    link_index: int
    display: str
    page: str
    anchor: str

    @property
    def without_language(self) -> bool:
        """Return whether neither anchor nor page name a language."""
        return not self.anchor and not self.page.startswith(
            RECONSTRUCTION_PREFIX
        )

    def split_anchor(self) -> tuple[str, str]:
        """Return the language and sense which the link names."""
        if self.anchor:
            lang, _, sense = self.anchor.partition(_ANCHOR_SEPARATOR)
            lang, sense = lang.replace("_", " "), sense.replace("_", " ")
        else:
            name = self.page.removeprefix(RECONSTRUCTION_PREFIX)
            lang, sense = name.partition("/")[0], ""
        if _link_anchor(self.page, lang, sense) != self.anchor:
            msg = f"Anchor {self.anchor!r} of {self.page!r} is not splittable"
            raise ValueError(msg)
        return lang, sense

    def to_cells(self, record_row: int) -> tuple[str, ...]:
        """Format this link entry as a TSV row tuple."""
        lang, sense = self.split_anchor()
        default = _default_link_page(self.display, lang)
        page = "" if self.display and self.page == default else self.page
        return (
            str(record_row),
            str(self.link_index),
            json_text(self.display),
            *(json_text(v) if v else "" for v in (page, lang, sense)),
        )

    def to_deferred_cells(self, record_row: int) -> tuple[str, ...]:
        """Format this link entry with its anchor left whole."""
        page = "" if self.display == self.page else self.page
        return (
            str(record_row),
            str(self.link_index),
            json_text(self.display),
            *(json_text(v) if v else "" for v in (page, self.anchor)),
        )


def extract_etymology_links(cell: str) -> tuple[EtymologyLinkRow, ...]:
    """Parse JSON ``etymology_links`` cell into relational rows."""
    if not cell or cell == "[]":
        return ()
    items = json.loads(cell)
    if not isinstance(items, list):
        msg = f"Expected JSON list for etymology_links, got {cell!r}"
        raise TypeError(msg)
    rows: list[EtymologyLinkRow] = []
    for idx, item in enumerate(items):
        if (
            not isinstance(item, list)
            or len(item) != _MERGE_ARG2
            or not all(isinstance(x, str) for x in item)
        ):
            msg = f"Unexpected etymology_links item: {item!r}"
            raise ValueError(msg)
        display, target = item
        page, _, anchor = target.partition("#")
        rows.append(
            EtymologyLinkRow(
                link_index=idx, display=display, page=page, anchor=anchor
            )
        )
    return tuple(rows)


class EtymologyLinkMerger:
    """Restore ``etymology_links`` from ``etymology_links.tsv``."""

    def __init__(self, path: Path, summary: Mapping[str, Any]) -> None:
        """Load relational etymology links keyed by ``record_row``."""
        self._rows: dict[int, list[list[str]]] = {}
        if not (meta := summary.get(ETYMOLOGY_LINKS_KEY)):
            return
        links_path = resolve_dictionary_path(
            path, str(summary["path"]), str(meta["path"])
        )
        columns = list(ETYMOLOGY_LINK_COLUMNS)
        dropped = meta.get(DROPPED_COLUMNS_KEY)
        for batch in read_tsv_batches_arrow(links_path, columns, dropped):
            row_nums = cast(
                "list[str]", batch.column("record_row").to_pylist()
            )
            cells = [
                str_column(batch, name) for name in ETYMOLOGY_LINK_JSON_COLUMNS
            ]
            for r_s, *values in zip(row_nums, *cells, strict=True):
                display, page, lang, sense = (
                    str(json.loads(v)) if v else "" for v in values
                )
                page = page or _default_link_page(display, lang)
                anchor = _link_anchor(page, lang, sense)
                target = f"{page}#{anchor}" if anchor else page
                self._rows.setdefault(int(r_s), []).append([display, target])

    @property
    def active(self) -> bool:
        """Return whether relational etymology links are attached."""
        return bool(self._rows)

    def merge_into(self, position: int, cells: dict[str, str]) -> None:
        """Restore ``etymology_links`` JSON cell at 1-based row."""
        links = self._rows.get(position)
        cells["etymology_links"] = json_text(links) if links else ""
