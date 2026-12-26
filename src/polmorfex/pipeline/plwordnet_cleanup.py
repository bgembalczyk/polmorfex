"""Stage 00b normalization and mergers for plWordNet."""

import json
import re
import unicodedata
from collections import Counter, defaultdict
from contextlib import ExitStack
from dataclasses import dataclass, field
from operator import itemgetter
from typing import TYPE_CHECKING, Any, ClassVar, cast

from polmorfex.core.io import (
    escape,
    json_text,
    read_tsv_batches_arrow,
    str_column,
    unescape,
)
from polmorfex.pipeline.constants import DROPPED_COLUMNS_KEY
from polmorfex.pipeline.form_cleanup import resolve_dictionary_path
from polmorfex.pipeline.listed_deferral import NO_HIT
from polmorfex.pipeline.plwordnet_relations import (
    PLWN_ALSO,
    PLWN_ID_SUFFIXES,
    PLWN_ONE_WAY_ALSO,
    PLWN_RELATION_KEYS,
    PlwnNodes,
    PlwnRelation,
    PlwnState,
    RelationType,
    defer_listed_relations,
    defer_wrong_sense_relations,
    expand_id,
    shorten_id,
    synset_parts_of_speech,
    with_inverses,
    without_inverses,
)
from polmorfex.pipeline.plwordnet_writer_base import (
    DEFERRED_RELATION_COLUMNS,
    DEFERRED_SENSE_COLUMNS,
    DEFERRED_SYNSET_REASON,
    MALFORMED_DEFINITION_REASON,
    PLACEHOLDER_EXAMPLE_REASON,
    PLWN_SOURCE,
    REPEATED_EXAMPLE_REASON,
    SYNONYM_DEFINITION_REASON,
    PlWordNetWriterBase,
    file_meta,
    open_sampled_tsv,
    strip_prefix,
)
from polmorfex.pipeline.singleton_lists.constants import DEFERRED_DIRNAME
from polmorfex.pipeline.text_cleanup import ZERO_WIDTH_RE

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping
    from pathlib import Path

    from polmorfex.pipeline.listed_deferral import Hit

PLWN_SYNSET_PREFIX = "plwn-syn-"
PLWN_UNIT_PREFIX = "plwn-unt-"
# A definition cut to "og.", with the rest of a tag, or with a stray
# mark before its text.
_MALFORMED_DEFINITION = re.compile(r"^og\.$|<as[0-9A-F]{3}>|^[$.:] ")
_SPACE_RUN = re.compile("[ \u00a0]+")
_TWO_LETTERS = re.compile(r"[^\W\d_]{2}")
# The longest example of small letters which is a code, not a phrase.
_CODE_LENGTH = 4

PLWN_SYNSETS_KEY = "plwordnet_synsets"
PLWN_ENTRIES_KEY = "plwordnet_entries"
PLWN_SYNSET_COLUMNS: tuple[str, ...] = ("id", "ili", "definition")
# ``position`` of an entry is its row number.
PLWN_ENTRY_COLUMNS: tuple[str, ...] = ("written_form", "part_of_speech")
PLWN_ENTRY_SOURCE_COLUMNS: frozenset[str] = frozenset(
    {
        "record.children.tag",
        "record.children.attributes.id",
        "record.children.attributes.synset",
        "record.children.children.tag",
        *(
            f"record.children.children.attributes.{key}"
            for key in PLWN_RELATION_KEYS
        ),
        "record.children.children.text",
    }
)
PLWN_SENSE_COLUMNS: tuple[str, ...] = ("entry_row", "sense_id", "synset_row")
PLWN_SENSE_REL_COLUMNS: tuple[str, ...] = (
    "sense_row",
    "relation_row",
    "target_row",
)
PLWN_SENSE_EX_COLUMNS: tuple[str, ...] = ("sense_row", "text")
PLWN_SYNSET_SOURCE_COLUMNS: frozenset[str] = frozenset(
    {
        "record.attributes.ili",
        "record.attributes.partOfSpeech",
        "record.children.tag",
        *(f"record.children.attributes.{key}" for key in PLWN_RELATION_KEYS),
        "record.children.text",
    }
)
PLWN_SYNSET_REL_COLUMNS: tuple[str, ...] = (
    "synset_row",
    "relation_row",
    "target_row",
)
PLWN_SYNSET_EX_COLUMNS: tuple[str, ...] = ("synset_row", "text")
PLWN_REL_TYPE_COLUMNS: tuple[str, ...] = ("relation", *RelationType._fields)
PLWN_POS_COLUMNS: tuple[str, ...] = ("synset_row", "part_of_speech")


def _is_malformed_definition(definition: str) -> bool:
    """Return whether a definition is cut or has a stray mark."""
    return _MALFORMED_DEFINITION.search(definition) is not None


def clean_text(text: str) -> str:
    """Return an example, a definition or a headword in clean form."""
    text = _SPACE_RUN.sub(" ", ZERO_WIDTH_RE.sub("", text)).strip(" ")
    return unicodedata.normalize("NFC", text)


def _is_placeholder_example(text: str) -> bool:
    """Return whether an example has no words, only a mark or code."""
    code = len(text) <= _CODE_LENGTH and text.isalpha() and text.islower()
    return code or not _TWO_LETTERS.search(text)


def _relation_columns(row: Mapping[str, str], prefix: str) -> list[list[Any]]:
    """Load the columns of the relation attributes below ``prefix``."""
    return [
        cast("list[Any]", json.loads(row[f"{prefix}.attributes.{key}"]))
        for key in PLWN_RELATION_KEYS
    ]


def extract_plwn_synset(
    row: Mapping[str, str],
) -> tuple[tuple[str, str, str, str, str], list[PlwnRelation], list[str]]:
    """Flatten one plWordNet synset row to normalized tuples."""
    raw_id = row["id"]
    short_id = strip_prefix(raw_id, PLWN_SYNSET_PREFIX, "synset id")
    ili = str(json.loads(row["record.attributes.ili"]))
    pos = str(json.loads(row["record.attributes.partOfSpeech"]))
    definition = ""
    relations: list[PlwnRelation] = []
    examples: list[str] = []

    raw_tags = row.get("record.children.tag", "")
    if raw_tags:
        tags = cast("list[str]", json.loads(raw_tags))
        attributes = _relation_columns(row, "record.children")
        texts = cast(
            "list[str | None]", json.loads(row["record.children.text"])
        )
        for idx, tag in enumerate(tags):
            if tag == "Definition":
                if idx != 0:
                    msg = f"Definition at index {idx} in {raw_id!r}"
                    raise ValueError(msg)
                definition = str(texts[idx])
            elif tag == "SynsetRelation":
                if examples:
                    msg = f"SynsetRelation after Example in {raw_id!r}"
                    raise ValueError(msg)
                relations.append(
                    PlwnRelation.of((col[idx] for col in attributes), raw_id)
                )
            elif tag == "Example":
                examples.append(str(texts[idx]))
            else:
                msg = f"Unexpected synset child tag {tag!r} in {raw_id!r}"
                raise ValueError(msg)
    return (
        (row["position"], short_id, ili, pos, definition),
        relations,
        examples,
    )


def load_relation_types(
    path: Path, dropped: Mapping[str, str]
) -> dict[str, RelationType]:
    """Load the attributes of each relation key.

    ``dropped`` gives the cells of the columns which the file lacks.
    """
    stored = [name for name in PLWN_REL_TYPE_COLUMNS if name not in dropped]
    lookup: dict[str, RelationType] = {}
    for batch in read_tsv_batches_arrow(path, stored):
        columns = [str_column(batch, col) for col in stored]
        for values in zip(*columns, strict=True):
            cells = dict(zip(stored, values, strict=True)) | dict(dropped)
            lookup[unescape(cells["relation"])] = RelationType(
                *(unescape(cells[name]) for name in RelationType._fields)
            )
    return lookup


def _read_columns(
    path: Path, columns: tuple[str, ...]
) -> Iterator[tuple[str, ...]]:
    """Stream the unescaped cells of ``columns``."""
    for batch in read_tsv_batches_arrow(path, list(columns)):
        cells = [str_column(batch, column) for column in columns]
        for values in zip(*cells, strict=True):
            yield tuple(unescape(value) for value in values)


def _companion_paths(
    table_path: Path, summary: Mapping[str, Any], meta: Mapping[str, Any]
) -> dict[str, Path]:
    """Return the path of each ``*_file`` entry of ``meta``."""
    return {
        name: resolve_dictionary_path(
            table_path, str(summary["path"]), str(entry["path"])
        )
        for name, entry in meta.items()
        if name.endswith("_file")
    }


def _read_ids(
    path: Path, column: str, meta: Mapping[str, Any], level: str
) -> list[str]:
    """Return the full identifier of each sense ("unit") or synset."""
    prefix = str(meta[f"{level}_id_prefix"])
    suffixes = cast("Mapping[str, str]", meta["id_suffixes"])
    return [
        f"{prefix}{expand_id(cell, suffixes)}"
        for (cell,) in _read_columns(path, (column,))
    ]


class _NodeChildren:
    """The relations and examples of the senses or synsets by row.

    The relations of the table are in memory, because a relation also
    gives the inverse relation of its target. Examples are streamed.
    """

    def __init__(
        self,
        paths: Mapping[str, Path],
        meta: Mapping[str, Any],
        tables: tuple[str, tuple[str, ...], tuple[str, ...]],
        ids: list[str],
    ) -> None:
        """Load the relations of the nodes with full ``ids``."""
        self._tag, rel_columns, ex_columns = tables
        self._types: dict[str, RelationType] = {}
        self._relations: dict[int, list[tuple[str, str, str]]] = {}
        self._examples: Iterator[tuple[int, list[str]]] = iter(())
        if path := paths.get("relation_types_file"):
            self._types = load_relation_types(
                path,
                meta["relation_types_file"].get(DROPPED_COLUMNS_KEY, {}),
            )
        if path := paths.get("relations_file"):
            # ``relation_row`` is the row of the type of the relation.
            keys = list(self._types)
            self._relations = with_inverses(
                (
                    (int(row), keys[int(relation) - 1], int(target))
                    for row, relation, target in _read_columns(
                        path, rel_columns
                    )
                ),
                self._types,
                ids,
            )
        if path := paths.get("examples_file"):
            self._examples = _iter_keyed_examples(path, ex_columns)
        self._ex_head = next(self._examples, None)

    def take(self, row_num: int) -> list[dict[str, object]]:
        """Return the child nodes of ``row_num``; rows only grow."""
        children: list[dict[str, object]] = [
            {
                "tag": self._tag,
                "attributes": {
                    "target": target,
                    **self._types[relation].attributes(),
                },
            }
            for target, _, relation in self._relations.pop(row_num, ())
        ]
        if self._ex_head is not None and self._ex_head[0] == row_num:
            children.extend(
                {"tag": "Example", "text": text} for text in self._ex_head[1]
            )
            self._ex_head = next(self._examples, None)
        return children


class PlWordNetSynsetMerger:
    """Merge normalized plWordNet synset companions into ``record``."""

    def __init__(self, table_path: Path, summary: Mapping[str, Any]) -> None:
        """Load what other tables say of synsets; open the examples."""
        meta: Mapping[str, Any] | None = summary.get(PLWN_SYNSETS_KEY)
        self._active = meta is not None
        if meta is None:
            return
        self._ids = _read_ids(table_path, "id", meta, "synset")
        paths = _companion_paths(table_path, summary, meta)
        exceptions = paths.get("pos_exceptions_file")
        self._pos = synset_parts_of_speech(
            (
                (int(entry_row), int(synset_row))
                for entry_row, synset_row in _read_columns(
                    paths["senses_file"], ("entry_row", "synset_row")
                )
                if synset_row
            ),
            [
                pos
                for (pos,) in _read_columns(
                    paths["lexical_entries_file"], ("part_of_speech",)
                )
            ],
            self._ids,
            {
                int(row): pos
                for row, pos in (
                    _read_columns(exceptions, PLWN_POS_COLUMNS)
                    if exceptions
                    else ()
                )
            },
        )
        self._children = _NodeChildren(
            paths,
            meta,
            (
                "SynsetRelation",
                PLWN_SYNSET_REL_COLUMNS,
                PLWN_SYNSET_EX_COLUMNS,
            ),
            self._ids,
        )

    @property
    def active(self) -> bool:
        """Return whether synset reconstruction is active."""
        return self._active

    def merge_into(self, row_num: int, cells: dict[str, str]) -> None:
        """Rebuild the cells of the synset in 1-based ``row_num``."""
        if not self._active:
            return
        ili = unescape(cells.pop("ili", ""))
        definition = unescape(cells.pop("definition", ""))
        cells["id"] = self._ids[row_num - 1]

        children = self._children.take(row_num)
        if definition:
            children.insert(0, {"tag": "Definition", "text": definition})
        node: dict[str, object] = {
            "attributes": {"ili": ili, "partOfSpeech": self._pos[row_num - 1]}
        }
        if children:
            node["children"] = children
        cells["record"] = json_text(node)


def extract_plwn_entry(
    row: Mapping[str, str],
) -> tuple[
    tuple[str, str, str],
    list[tuple[str, str, list[PlwnRelation], list[str]]],
]:
    """Flatten one plWordNet lexical entry to normalized rows."""
    pos_num = row["position"]
    tags = cast("list[str]", json.loads(row["record.children.tag"]))
    if not tags or tags[0] != "Lemma" or any(t != "Sense" for t in tags[1:]):
        msg = f"Unexpected lexical entry child tags in {pos_num}: {tags!r}"
        raise ValueError(msg)
    sids = cast(
        "list[str | None]", json.loads(row["record.children.attributes.id"])
    )
    ssyns = cast(
        "list[str | None]",
        json.loads(row["record.children.attributes.synset"]),
    )
    ctags = cast(
        "list[list[str] | None]",
        json.loads(row["record.children.children.tag"]),
    )
    if sids[0] is not None or ssyns[0] is not None or ctags[0] is not None:
        msg = f"Unexpected Lemma attributes/children in {pos_num}"
        raise ValueError(msg)
    attributes = _relation_columns(row, "record.children.children")
    ctexts = cast(
        "list[list[str | None] | None]",
        json.loads(row["record.children.children.text"]),
    )
    senses: list[tuple[str, str, list[PlwnRelation], list[str]]] = []
    for k in range(1, len(tags)):
        raw_id = str(sids[k])
        sense_id = strip_prefix(raw_id, PLWN_UNIT_PREFIX, "sense id")
        synset_id = strip_prefix(
            str(ssyns[k]), PLWN_SYNSET_PREFIX, "sense synset"
        )
        rels: list[PlwnRelation] = []
        exs: list[str] = []
        texts = ctexts[k] or []
        for j, kt in enumerate(ctags[k] or []):
            if kt == "SenseRelation":
                if exs:
                    msg = f"SenseRelation after Example in sense {raw_id!r}"
                    raise ValueError(msg)
                rels.append(
                    PlwnRelation.of((col[k][j] for col in attributes), raw_id)
                )
            elif kt == "Example":
                exs.append(str(texts[j]))
            else:
                msg = f"Unexpected sense child tag {kt!r} in {raw_id!r}"
                raise ValueError(msg)
        senses.append((sense_id, synset_id, rels, exs))
    return (pos_num, row["written_form"], row["part_of_speech"]), senses


def _iter_keyed_examples(
    path: Path, columns: tuple[str, ...]
) -> Iterator[tuple[int, list[str]]]:
    """Stream grouped ``(row_num, [text, ...])``."""
    key_col, t_col = columns
    current: int | None = None
    items: list[str] = []
    for batch in read_tsv_batches_arrow(path, list(columns)):
        rows = str_column(batch, key_col)
        texts = str_column(batch, t_col)
        for r_s, tx in zip(rows, texts, strict=True):
            r_num = int(r_s)
            if current is not None and r_num != current:
                yield current, items
                items = []
            current = r_num
            items.append(unescape(tx))
    if current is not None:
        yield current, items


class PlWordNetEntryMerger:
    """Merge normalized plWordNet senses and children into entries."""

    def __init__(self, table_path: Path, summary: Mapping[str, Any]) -> None:
        """Load the senses and their relations; open the examples."""
        meta: Mapping[str, Any] | None = summary.get(PLWN_ENTRIES_KEY)
        self._active = meta is not None
        # The sense row and the attributes of each sense of an entry.
        self._senses: defaultdict[int, list[tuple[int, dict[str, str]]]] = (
            defaultdict(list)
        )
        if meta is None:
            return
        paths = _companion_paths(table_path, summary, meta)
        ids: list[str] = []
        if path := paths.get("senses_file"):
            ids = _read_ids(path, "sense_id", meta, "unit")
            synsets = _read_ids(paths["synsets_file"], "id", meta, "synset")
            links = _read_columns(path, ("entry_row", "synset_row"))
            for row, (entry_row, synset_row) in enumerate(links, start=1):
                attributes = {"id": ids[row - 1]}
                # A sense of a synset which left has no synset.
                if synset_row:
                    attributes["synset"] = synsets[int(synset_row) - 1]
                self._senses[int(entry_row)].append((row, attributes))
        self._children = _NodeChildren(
            paths,
            meta,
            ("SenseRelation", PLWN_SENSE_REL_COLUMNS, PLWN_SENSE_EX_COLUMNS),
            ids,
        )

    @property
    def active(self) -> bool:
        """Return whether entry reconstruction is active."""
        return self._active

    def merge_into(self, row_num: int, cells: dict[str, str]) -> None:
        """Rebuild ``record`` JSON for 1-based entry ``row_num``."""
        if not self._active:
            return
        nodes: list[dict[str, object]] = [{"tag": "Lemma"}]
        for sense_row, attributes in self._senses.pop(row_num, ()):
            node: dict[str, object] = {
                "tag": "Sense",
                "attributes": attributes,
            }
            if children := self._children.take(sense_row):
                node["children"] = children
            nodes.append(node)
        cells["record"] = json_text({"children": nodes})


def write_plwn_relation_types(
    root: Path,
    directory: Path,
    rel_types: Mapping[str, RelationType],
    *,
    listed: bool,
    public: bool = True,
) -> dict[str, Any] | None:
    """Write shared ``relation_types.tsv`` and return its summary."""
    if not rel_types:
        return None
    target = directory / "relation_types.tsv"
    # The relations of the types with an identifier are all deferred.
    dropped = {"dc_identifier": ""} if listed else {}
    stored = tuple(
        name for name in PLWN_REL_TYPE_COLUMNS if name not in dropped
    )
    with ExitStack() as stack:
        writer = open_sampled_tsv(stack, target, stored)
        for key, found in sorted(rel_types.items()):
            row = dict(zip(PLWN_REL_TYPE_COLUMNS, (key, *found), strict=True))
            if any(row[name] != cell for name, cell in dropped.items()):
                msg = f"Relation type {key!r} has a left out value: {row}"
                raise ValueError(msg)
            cells = tuple(escape(row[name]) for name in stored)
            writer.write_public(
                cells,
                [*cells, PLWN_SOURCE] if public else None,
                sampled=True,
                key=key,
            )
    meta = file_meta(root, writer, PLWN_REL_TYPE_COLUMNS)
    if dropped:
        meta[DROPPED_COLUMNS_KEY] = dropped
    return meta


def _write_relations(
    root: Path,
    target: Path,
    columns: tuple[str, ...],
    found: tuple[PlwnNodes, list[tuple[int, str, int]], list[str]],
    *,
    public: bool,
) -> dict[str, Any]:
    """Write one side of the relations of the nodes.

    ``found`` are the nodes, the kept relations and the relation keys
    in the order of ``relation_types.tsv``.
    """
    nodes, relations, keys = found
    type_rows = {key: row for row, key in enumerate(keys, start=1)}
    if not relations:
        return {}
    with ExitStack() as stack:
        writer = open_sampled_tsv(stack, target, columns)
        for row, relation, target_row in relations:
            cells = (str(row), str(type_rows[relation]), str(target_row))
            sampled, key = nodes.sampling[row - 1]
            writer.write_public(
                cells,
                [*cells, PLWN_SOURCE] if public else None,
                sampled=sampled,
                key=key,
            )
    meta = file_meta(root, writer, columns)
    meta["affected_rows"] = len({row for row, _, _ in relations})
    return {"relations_file": meta}


def _write_senses(
    root: Path, target: Path, state: PlwnState, *, public: bool
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Write ``senses.tsv`` with the rows of the entries and synsets.

    A sense of a synset which left has no synset row, and its link is
    listed in the deferred table. Return the entries of both tables.
    """
    if not state.links:
        return {}, {}
    lost: list[tuple[tuple[str, ...], tuple[bool, str]]] = []
    with ExitStack() as stack:
        writer = open_sampled_tsv(stack, target, PLWN_SENSE_COLUMNS)
        for sense_id, (entry_row, synset_id), sampling in zip(
            state.senses.rows, state.links, state.senses.sampling, strict=True
        ):
            synset_row = state.synsets.rows.get(synset_id)
            if synset_row is None:
                if synset_id not in state.synsets.aside:
                    msg = f"Sense {sense_id!r} of unknown {synset_id!r}"
                    raise ValueError(msg)
                link = (sense_id, synset_id, DEFERRED_SYNSET_REASON)
                lost.append((tuple(escape(c) for c in link), sampling))
            short_id = shorten_id(sense_id.removeprefix(PLWN_UNIT_PREFIX))
            cells = (
                str(entry_row),
                escape(short_id),
                "" if synset_row is None else str(synset_row),
            )
            sampled, key = sampling
            writer.write_public(
                cells,
                [*cells, PLWN_SOURCE] if public else None,
                sampled=sampled,
                key=key,
            )
    meta = file_meta(root, writer, PLWN_SENSE_COLUMNS)
    meta["affected_rows"] = len({entry_row for entry_row, _ in state.links})
    if not lost:
        return {"senses_file": meta}, {}
    path = root / DEFERRED_DIRNAME / target.relative_to(root)
    with ExitStack() as stack:
        writer = open_sampled_tsv(stack, path, DEFERRED_SENSE_COLUMNS)
        for values, (sampled, key) in lost:
            writer.write_public(
                values,
                [*values, PLWN_SOURCE] if public else None,
                sampled=sampled,
                key=key,
            )
    deferred = file_meta(root, writer, DEFERRED_SENSE_COLUMNS)
    deferred["reasons"] = {DEFERRED_SYNSET_REASON: len(lost)}
    return {"senses_file": meta}, {"deferred_senses_file": deferred}


def _check_parts_of_speech(state: PlwnState) -> None:
    """Refuse a synset whose part of speech is not of its entries.

    All synsets and senses are checked, also those which left.
    """
    found: dict[str, str] = {}
    for _, pos, synset_id in state.all_senses.values():
        if found.setdefault(synset_id, pos) != pos:
            msg = (
                f"Synset {synset_id!r} has senses of the parts of speech"
                f" {found[synset_id]!r} and {pos!r}"
            )
            raise ValueError(msg)
    if unknown := found.keys() - state.synset_pos.keys():
        msg = f"Senses of unknown synsets {sorted(unknown)[:3]}"
        raise ValueError(msg)
    for synset_id, pos in state.synset_pos.items():
        if synset_id not in found:
            msg = f"Synset {synset_id!r} has no sense"
            raise ValueError(msg)
        if pos != found[synset_id]:
            msg = (
                f"Synset {synset_id!r} is {pos!r}, but its entries"
                f" {found[synset_id]!r}"
            )
            raise ValueError(msg)


def _write_pos_exceptions(
    root: Path, directory: Path, state: PlwnState, *, public: bool
) -> dict[str, Any]:
    """Write the part of speech of the synsets without a sense row.

    Reading takes it from the entries of the senses, which these synsets
    lost.
    """
    covered = {synset_id for _, synset_id in state.links}
    lost = [
        (row, synset_id)
        for synset_id, row in state.synsets.rows.items()
        if synset_id not in covered
    ]
    if not lost:
        return {}
    target = directory / "synset_pos_exceptions.tsv"
    with ExitStack() as stack:
        writer = open_sampled_tsv(stack, target, PLWN_POS_COLUMNS)
        for row, synset_id in lost:
            cells = (str(row), escape(state.synset_pos[synset_id]))
            sampled, key = state.synsets.sampling[row - 1]
            writer.write_public(
                cells,
                [*cells, PLWN_SOURCE] if public else None,
                sampled=sampled,
                key=key,
            )
    meta = file_meta(root, writer, PLWN_POS_COLUMNS)
    return {"pos_exceptions_file": meta}


def _write_deferred_relations(
    root: Path, target: Path, nodes: PlwnNodes, *, public: bool
) -> dict[str, Any]:
    """Write the deferred relations of ``nodes`` in source order."""
    if not nodes.deferred:
        return {}
    path = root / DEFERRED_DIRNAME / target.relative_to(root)
    with ExitStack() as stack:
        writer = open_sampled_tsv(stack, path, DEFERRED_RELATION_COLUMNS)
        for row, found in sorted(nodes.deferred, key=itemgetter(0)):
            cells = tuple(escape(cell) for cell in found)
            sampled, key = nodes.sampling[row - 1]
            writer.write_public(
                cells,
                [*cells, PLWN_SOURCE] if public else None,
                sampled=sampled,
                key=key,
            )
    meta = file_meta(root, writer, DEFERRED_RELATION_COLUMNS)
    meta["reasons"] = dict(Counter(found[-1] for _, found in nodes.deferred))
    return {f"deferred_{target.stem}_file": meta}


def write_plwn_links(
    root: Path, directory: Path, state: PlwnState, *, public: bool
) -> dict[str, tuple[dict[str, Any], dict[str, Any]]]:
    """Write the tables that need the rows of all other tables.

    Return the SUMMARY entries of each main table by its key: the ones
    below the key and the ones of its deferred relations.
    """
    defer_wrong_sense_relations(state)
    defer_listed_relations(state)
    senses = without_inverses(state.senses)
    synsets = without_inverses(state.synsets)
    if any(key == PLWN_ONE_WAY_ALSO for _, key, _ in senses + synsets):
        state.types[PLWN_ONE_WAY_ALSO] = state.types[PLWN_ALSO]._replace(
            inverse=""
        )
    # Only the types of the stored relations and of their inverses.
    used = {key for _, key, _ in senses + synsets}
    used |= {state.types[key].inverse for key in used} - {""}
    written = {key: state.types[key] for key in used}
    keys = sorted(written)
    types = write_plwn_relation_types(
        root, directory, written, listed=state.listed, public=public
    )
    shared, lost_senses = _write_senses(
        root, directory / "senses.tsv", state, public=public
    )
    _check_parts_of_speech(state)
    exceptions = _write_pos_exceptions(root, directory, state, public=public)
    if types is not None:
        shared["relation_types_file"] = types
    found = {}
    for key, name, columns, nodes, kept in (
        (
            PLWN_ENTRIES_KEY,
            "sense_relations.tsv",
            PLWN_SENSE_REL_COLUMNS,
            state.senses,
            senses,
        ),
        (
            PLWN_SYNSETS_KEY,
            "synset_relations.tsv",
            PLWN_SYNSET_REL_COLUMNS,
            state.synsets,
            synsets,
        ),
    ):
        target = directory / name
        relations = _write_relations(
            root, target, columns, (nodes, kept, keys), public=public
        )
        deferred = _write_deferred_relations(
            root, target, nodes, public=public
        )
        if key == PLWN_SYNSETS_KEY:
            found[key] = (relations | shared | exceptions, deferred)
        else:
            found[key] = (relations | shared, deferred | lost_senses)
    return found


@dataclass(slots=True)
class PlWordNetSynsetWriter(PlWordNetWriterBase):
    """Write normalized plWordNet synset companion tables."""

    ex_rows: int = 0
    seen: int = 0
    position_offset: int | None = None
    _headwords: defaultdict[str, set[str]] = field(
        default_factory=lambda: defaultdict(set)
    )
    ex_table: ClassVar[str] = "synset_examples.tsv"
    ex_columns: ClassVar[tuple[str, ...]] = PLWN_SYNSET_EX_COLUMNS

    def _is_headword(self, synset_id: str, definition: str) -> bool:
        """Return whether a definition only repeats a headword."""
        if not self._headwords:
            if not self.state.entries_seen:
                msg = "plWordNet synsets come before the lexical entries"
                raise ValueError(msg)
            for form, _, linked in self.state.all_senses.values():
                self._headwords[linked].add(form.casefold())
        found = definition.removesuffix(".").casefold()
        return found in self._headwords.get(synset_id, ())

    def written(self, row: Mapping[str, str]) -> tuple[dict[str, str], Hit]:
        """Return the listed cells and why the definition is wrong."""
        flat, _, _ = extract_plwn_synset(row)
        _, _, ili, _, raw_definition = flat
        definition = clean_text(raw_definition)
        reason = ""
        if _is_malformed_definition(definition):
            reason = MALFORMED_DEFINITION_REASON
        elif definition and self._is_headword(row["id"], definition):
            reason = SYNONYM_DEFINITION_REASON
        if reason:
            return {"ili": ili, "definition": ""}, (reason, ("definition",))
        return {"ili": ili, "definition": definition}, NO_HIT

    def _learn(self, synset_id: str, position: str, pos: str) -> None:
        """Check the numbering and keep what the other tables need."""
        self.seen += 1
        offset = int(position) - self.seen
        if self.position_offset is None:
            self.position_offset = offset
        if offset != self.position_offset:
            msg = f"Gap in the synset numbers before {synset_id!r}"
            raise ValueError(msg)
        self.state.synset_pos[synset_id] = pos

    def set_aside(self, row: Mapping[str, str]) -> None:
        """Take note of a synset which leaves the table."""
        flat, _, _ = extract_plwn_synset(row)
        position, _, _, pos, _ = flat
        self._learn(row["id"], position, pos)
        self.state.synsets.add_aside(row["id"])

    def write_row(
        self,
        stack: ExitStack,
        row_num: int,
        row: Mapping[str, str],
        *,
        sampled: bool,
        key: str,
    ) -> tuple[str, str, str]:
        """Extract one synset row and stream relations/examples."""
        flat, relations, examples = extract_plwn_synset(row)
        position, short_id, ili, pos, raw_definition = flat
        self._learn(row["id"], position, pos)
        self._add_node(
            self.state.synsets,
            row["id"],
            relations,
            sampling=(sampled, key),
        )
        if examples:
            self.ex_rows += 1
            self._stream_examples(
                stack,
                row_num,
                [clean_text(text) for text in examples],
                sampled=sampled,
                key=key,
            )
        return (
            escape(shorten_id(short_id)),
            escape(ili),
            escape(clean_text(raw_definition)),
        )

    def summary(self) -> dict[str, Any]:
        """Build ``plwordnet_synsets`` SUMMARY metadata."""
        return {
            "synset_id_prefix": PLWN_SYNSET_PREFIX,
            "id_suffixes": dict(PLWN_ID_SUFFIXES),
            **self._examples_entry(self.ex_rows),
        }


@dataclass(slots=True)
class PlWordNetEntryWriter(PlWordNetWriterBase):
    """Write normalized plWordNet lexical entry companion tables."""

    ex_affected: int = 0
    duplicate_examples: int = 0
    repeated_examples: frozenset[str] = frozenset()
    ex_table: ClassVar[str] = "sense_examples.tsv"
    ex_columns: ClassVar[tuple[str, ...]] = PLWN_SENSE_EX_COLUMNS

    def written(self, row: Mapping[str, str]) -> tuple[dict[str, str], Hit]:
        """Return the listed cells of an entry."""
        (_, written_form, _), _ = extract_plwn_entry(row)
        return {"written_form": clean_text(unescape(written_form))}, NO_HIT

    def count_examples(self, rows: Iterable[Mapping[str, str]]) -> None:
        """Find the examples which more than one sense would have."""
        found: Counter[str] = Counter()
        for row in rows:
            for _, _, _, examples in extract_plwn_entry(row)[1]:
                found.update(
                    {
                        text
                        for text in map(clean_text, examples)
                        if not _is_placeholder_example(text)
                    }
                )
        self.repeated_examples = frozenset(
            text for text, number in found.items() if number > 1
        )

    def _usable_examples(
        self,
        stack: ExitStack,
        sense_id: str,
        texts: list[str],
        *,
        sampled: bool,
        key: str,
    ) -> list[str]:
        """Return the clean examples of one sense, each one once."""
        seen: set[str] = set()
        kept: list[str] = []
        for text in texts:
            cleaned = clean_text(text)
            reason = ""
            if _is_placeholder_example(cleaned):
                reason = PLACEHOLDER_EXAMPLE_REASON
            elif cleaned in seen:
                self.duplicate_examples += 1
                continue
            else:
                seen.add(cleaned)
                if cleaned in self.repeated_examples:
                    reason = REPEATED_EXAMPLE_REASON
            if reason:
                self._defer(
                    stack,
                    "sense_examples",
                    (sense_id, escape(text), reason),
                    sampled=sampled,
                    key=key,
                )
            else:
                kept.append(cleaned)
        return kept

    def _learn(
        self, row: Mapping[str, str]
    ) -> tuple[str, str, list[tuple[str, str, list[PlwnRelation], list[str]]]]:
        """Check the numbering and keep what the other tables need."""
        (position, written_form, pos), senses = extract_plwn_entry(row)
        headword = clean_text(unescape(written_form))
        self.state.entries_seen += 1
        if int(position) != self.state.entries_seen:
            msg = f"Entry {position} is not in row {self.state.entries_seen}"
            raise ValueError(msg)
        for sense_id, synset_id, _, _ in senses:
            self.state.all_senses[f"{PLWN_UNIT_PREFIX}{sense_id}"] = (
                headword,
                unescape(pos),
                f"{PLWN_SYNSET_PREFIX}{synset_id}",
            )
        return headword, pos, senses

    def set_aside(self, row: Mapping[str, str]) -> None:
        """Take note of an entry which leaves the table."""
        _, _, senses = self._learn(row)
        for sense_id, *_ in senses:
            self.state.senses.add_aside(f"{PLWN_UNIT_PREFIX}{sense_id}")

    def write_row(
        self,
        stack: ExitStack,
        row_num: int,
        row: Mapping[str, str],
        *,
        sampled: bool,
        key: str,
    ) -> tuple[str, str]:
        """Extract one entry and stream senses, relations, examples."""
        headword, pos, senses = self._learn(row)
        for sense_id, synset_id, relations, examples in senses:
            unit_id = f"{PLWN_UNIT_PREFIX}{sense_id}"
            sense_row = self._add_node(
                self.state.senses,
                unit_id,
                relations,
                sampling=(sampled, key),
            )
            self.state.links.append(
                (row_num, f"{PLWN_SYNSET_PREFIX}{synset_id}")
            )
            if usable := self._usable_examples(
                stack, unit_id, examples, sampled=sampled, key=key
            ):
                self.ex_affected += 1
                self._stream_examples(
                    stack, sense_row, usable, sampled=sampled, key=key
                )
        return escape(headword), pos

    def summary(self) -> dict[str, Any]:
        """Build ``plwordnet_entries`` SUMMARY metadata."""
        return {
            "unit_id_prefix": PLWN_UNIT_PREFIX,
            "synset_id_prefix": PLWN_SYNSET_PREFIX,
            "id_suffixes": dict(PLWN_ID_SUFFIXES),
            "removed_duplicate_examples": self.duplicate_examples,
            **self._examples_entry(self.ex_affected),
        }
