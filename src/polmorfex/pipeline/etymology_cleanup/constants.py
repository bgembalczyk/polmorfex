"""Constants of the Kaikki etymology cleanup package."""

import re

from polmorfex.core.source_registry import (
    SourceRegistry,
    SourceSet,
)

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
ANCHOR_SEPARATOR = ":_"
# Node columns left out of the table while they hold these cells.
ETYMOLOGY_NODE_DEFAULTS: dict[str, str] = {
    "template_index": "0",
    "arg_index": "3",
    "uncertain": "false",
}
MERGE_ARG2 = 2
MERGE_ARG3 = 3

LANG_PREFIX_RE = re.compile(r"^(?P<lang>[A-Za-z][A-Za-z0-9-]*):(?P<rest>.+)$")
HTML_TAG_RE = re.compile(r"</?[A-Za-z][A-Za-z0-9]*(?:\s+[^>]*)?>")
KNOWN_MOD_RE = re.compile(r"<(?:id|alt|t|ety):|<unc>")
RAW_OBJ_RE = re.compile(r"<(?:TEMPLATE|LINK|URL)\(")
WHITESPACE_RE = re.compile(r"\s+")

__all__ = [
    "ANCHOR_SEPARATOR",
    "DEFERRED_LINKS_KEY",
    "DEFERRED_LINK_COLUMNS",
    "DEFERRED_LINK_JSON_COLUMNS",
    "ETYMOLOGY_ARG_COLUMNS",
    "ETYMOLOGY_CLEANUP_SOURCES",
    "ETYMOLOGY_LINKS_KEY",
    "ETYMOLOGY_LINK_COLUMNS",
    "ETYMOLOGY_LINK_JSON_COLUMNS",
    "ETYMOLOGY_NODES_KEY",
    "ETYMOLOGY_NODE_COLUMNS",
    "ETYMOLOGY_NODE_DEFAULTS",
    "ETYMOLOGY_NODE_JSON_COLUMNS",
    "ETYMOLOGY_NODE_MODIFIER_COLUMNS",
    "ETYMOLOGY_NODE_MODIFIER_REASON",
    "ETYMON_TEMPLATES",
    "GLOSSARY_LINKS",
    "HTML_TAG_RE",
    "KNOWN_MOD_RE",
    "LANG_PREFIX_RE",
    "LINK_WITHOUT_LANGUAGE_REASON",
    "MERGE_ARG2",
    "MERGE_ARG3",
    "RAW_OBJ_RE",
    "RECONSTRUCTION_PREFIX",
    "UNPARSABLE_ETYMOLOGY_REASON",
    "WHITESPACE_RE",
]
