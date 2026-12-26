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
from polmorfex.pipeline.form_cleanup import resolve_dictionary_path
from polmorfex.pipeline.singleton_lists.constants import (
    CONSTANT_COLUMNS_KEY,
    DEFERRED_DIRNAME,
    DERIVED_TEMPLATE_COLUMNS_KEY,
)
from polmorfex.pipeline.text_cleanup import ZERO_WIDTH_RE
from polmorfex.source_modules.plwordnet.cleanup.plwordnet_relations import (
    PLWN_ALSO,
    PLWN_ID_SUFFIXES,
    PLWN_ONE_WAY_ALSO,
    PLWN_RELATION_KEYS,
    PlwnNodes,
    PlwnRelation,
    PlwnState,
    RelationType,
    defer_wrong_sense_relations,
    expand_id,
    shorten_id,
    synset_parts_of_speech,
    with_inverses,
    without_inverses,
)
from polmorfex.source_modules.plwordnet.cleanup.plwordnet_writer_base import (
    DEFERRED_RELATION_COLUMNS,
    MALFORMED_DEFINITION_REASON,
    PLACEHOLDER_EXAMPLE_REASON,
    PLWN_SOURCE,
    SYNONYM_DEFINITION_REASON,
    PlWordNetWriterBase,
    file_meta,
    open_sampled_tsv,
    strip_prefix,
)

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping
    from pathlib import Path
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


def load_relation_types(path: Path) -> dict[str, RelationType]:
    """Load the attributes of each relation key."""
    lookup: dict[str, RelationType] = {}
    for batch in read_tsv_batches_arrow(path, list(PLWN_REL_TYPE_COLUMNS)):
        columns = [str_column(batch, col) for col in PLWN_REL_TYPE_COLUMNS]
        for key, *cells in zip(*columns, strict=True):
            lookup[unescape(key)] = RelationType(*(unescape(c) for c in cells))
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
        tables: tuple[str, tuple[str, ...], tuple[str, ...]],
        ids: list[str],
    ) -> None:
        """Load the relations of the nodes with full ``ids``."""
        self._tag, rel_columns, ex_columns = tables
        self._types: dict[str, RelationType] = {}
        self._relations: dict[int, list[tuple[str, str, str]]] = {}
        self._examples: Iterator[tuple[int, list[str]]] = iter(())
        if path := paths.get("relation_types_file"):
            self._types = load_relation_types(path)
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
        self._offset = int(meta["position_offset"])
        self._ids = _read_ids(table_path, "id", meta, "synset")
        paths = _companion_paths(table_path, summary, meta)
        self._pos = synset_parts_of_speech(
            (
                (int(entry_row), int(synset_row))
                for entry_row, synset_row in _read_columns(
                    paths["senses_file"], ("entry_row", "synset_row")
                )
            ),
            [
                pos
                for (pos,) in _read_columns(
                    paths["lexical_entries_file"], ("part_of_speech",)
                )
            ],
            self._ids,
        )
        self._children = _NodeChildren(
            paths,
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

    @classmethod
    def native_columns(cls, summary: Mapping[str, Any]) -> list[str] | None:
        """Return the columns of a synset table, else ``None``."""
        if PLWN_SYNSETS_KEY not in summary:
            return None
        return [
            "position",
            "id",
            "record",
            *summary.get(CONSTANT_COLUMNS_KEY, ()),
        ]

    def number_into(self, row_num: int, cells: dict[str, str]) -> None:
        """Do nothing; the position of a synset is set when merged."""

    def merge_into(self, row_num: int, cells: dict[str, str]) -> None:
        """Rebuild the cells of the synset in 1-based ``row_num``."""
        if not self._active:
            return
        ili = unescape(cells.pop("ili", ""))
        definition = unescape(cells.pop("definition", ""))
        cells["position"] = str(row_num + self._offset)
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
                attributes = {
                    "id": ids[row - 1],
                    "synset": synsets[int(synset_row) - 1],
                }
                self._senses[int(entry_row)].append((row, attributes))
        self._children = _NodeChildren(
            paths,
            ("SenseRelation", PLWN_SENSE_REL_COLUMNS, PLWN_SENSE_EX_COLUMNS),
            ids,
        )

    @property
    def active(self) -> bool:
        """Return whether entry reconstruction is active."""
        return self._active

    @classmethod
    def native_columns(cls, summary: Mapping[str, Any]) -> list[str] | None:
        """Return the columns of an entry table, else ``None``."""
        if PLWN_ENTRIES_KEY not in summary:
            return None
        return [
            "position",
            "written_form",
            "part_of_speech",
            *summary.get(DERIVED_TEMPLATE_COLUMNS_KEY, ()),
            "record",
            *summary.get(CONSTANT_COLUMNS_KEY, ()),
        ]

    def number_into(self, row_num: int, cells: dict[str, str]) -> None:
        """Set ``position``, from which the ``id`` of an entry comes."""
        if self._active:
            cells["position"] = str(row_num)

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
    public: bool = True,
) -> dict[str, Any] | None:
    """Write shared ``relation_types.tsv`` and return its summary."""
    if not rel_types:
        return None
    target = directory / "relation_types.tsv"
    with ExitStack() as stack:
        writer = open_sampled_tsv(stack, target, PLWN_REL_TYPE_COLUMNS)
        for key, found in sorted(rel_types.items()):
            cells = (escape(key), *(escape(cell) for cell in found))
            writer.write_public(
                cells,
                [*cells, PLWN_SOURCE] if public else None,
                sampled=True,
                key=key,
            )
    return file_meta(root, writer, PLWN_REL_TYPE_COLUMNS)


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
) -> dict[str, Any]:
    """Write ``senses.tsv`` with the rows of the entries and synsets."""
    if not state.links:
        return {}
    with ExitStack() as stack:
        writer = open_sampled_tsv(stack, target, PLWN_SENSE_COLUMNS)
        for sense_id, (entry_row, synset_id), (sampled, key) in zip(
            state.senses.rows, state.links, state.senses.sampling, strict=True
        ):
            if synset_id not in state.synsets.rows:
                msg = f"Sense {sense_id!r} of unknown {synset_id!r}"
                raise ValueError(msg)
            short_id = shorten_id(sense_id.removeprefix(PLWN_UNIT_PREFIX))
            cells = (
                str(entry_row),
                escape(short_id),
                str(state.synsets.rows[synset_id]),
            )
            writer.write_public(
                cells,
                [*cells, PLWN_SOURCE] if public else None,
                sampled=sampled,
                key=key,
            )
    meta = file_meta(root, writer, PLWN_SENSE_COLUMNS)
    meta["affected_rows"] = len({entry_row for entry_row, _ in state.links})
    return {"senses_file": meta}


def _check_parts_of_speech(state: PlwnState) -> None:
    """Refuse a synset whose part of speech is not of its entries."""
    rows = state.synsets.rows
    derived = synset_parts_of_speech(
        ((entry_row, rows[synset_id]) for entry_row, synset_id in state.links),
        state.entry_pos,
        list(rows),
    )
    for synset_id, pos, found in zip(
        rows, state.synset_pos, derived, strict=True
    ):
        if pos != found:
            msg = f"Synset {synset_id!r} is {pos!r}, but its entries {found!r}"
            raise ValueError(msg)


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
    senses = without_inverses(state.senses)
    synsets = without_inverses(state.synsets)
    if any(key == PLWN_ONE_WAY_ALSO for _, key, _ in senses + synsets):
        state.types[PLWN_ONE_WAY_ALSO] = state.types[PLWN_ALSO]._replace(
            inverse=""
        )
    keys = sorted(state.types)
    types = write_plwn_relation_types(
        root, directory, state.types, public=public
    )
    shared = _write_senses(
        root, directory / "senses.tsv", state, public=public
    )
    _check_parts_of_speech(state)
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
        found[key] = (
            relations | shared,
            _write_deferred_relations(root, target, nodes, public=public),
        )
    return found


@dataclass(slots=True)
class PlWordNetSynsetWriter(PlWordNetWriterBase):
    """Write normalized plWordNet synset companion tables."""

    ex_rows: int = 0
    position_offset: int | None = None
    _headwords: defaultdict[str, set[str]] = field(
        default_factory=lambda: defaultdict(set)
    )
    ex_table: ClassVar[str] = "synset_examples.tsv"
    ex_columns: ClassVar[tuple[str, ...]] = PLWN_SYNSET_EX_COLUMNS
    columns: ClassVar[tuple[str, ...]] = PLWN_SYNSET_COLUMNS
    summary_key: ClassVar[str] = PLWN_SYNSETS_KEY

    def _is_headword(self, synset_id: str, definition: str) -> bool:
        """Return whether a definition only repeats a headword."""
        if not self._headwords:
            forms = self.state.entry_forms
            if not forms:
                msg = "plWordNet synsets come before the lexical entries"
                raise ValueError(msg)
            for entry_row, linked in self.state.links:
                self._headwords[linked].add(forms[entry_row - 1].casefold())
        found = definition.removesuffix(".").casefold()
        return found in self._headwords.get(synset_id, ())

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
        definition = clean_text(raw_definition)
        reason = ""
        if _is_malformed_definition(definition):
            reason = MALFORMED_DEFINITION_REASON
        elif definition and self._is_headword(row["id"], definition):
            reason = SYNONYM_DEFINITION_REASON
        if reason:
            self._defer(
                stack,
                "synset_definitions",
                (row["id"], escape(raw_definition), reason),
                sampled=sampled,
                key=key,
            )
            definition = ""
        found_row = self._add_node(
            self.state.synsets,
            row["id"],
            relations,
            sampling=(sampled, key),
        )
        offset = int(position) - row_num
        if self.position_offset is None:
            self.position_offset = offset
        if found_row != row_num or offset != self.position_offset:
            msg = f"Gap in the synset numbers before {row['id']!r}"
            raise ValueError(msg)
        self.state.synset_pos.append(pos)
        if examples:
            self.ex_rows += 1
            self._stream_examples(
                stack,
                row_num,
                [clean_text(text) for text in examples],
                sampled=sampled,
                key=key,
            )
        return (escape(shorten_id(short_id)), escape(ili), escape(definition))

    def summary(self) -> dict[str, Any]:
        """Build ``plwordnet_synsets`` SUMMARY metadata."""
        return {
            "synset_id_prefix": PLWN_SYNSET_PREFIX,
            "id_suffixes": dict(PLWN_ID_SUFFIXES),
            "position_offset": self.position_offset,
            **self._examples_entry(self.ex_rows),
        }


@dataclass(slots=True)
class PlWordNetEntryWriter(PlWordNetWriterBase):
    """Write normalized plWordNet lexical entry companion tables."""

    ex_affected: int = 0
    duplicate_examples: int = 0
    ex_table: ClassVar[str] = "sense_examples.tsv"
    ex_columns: ClassVar[tuple[str, ...]] = PLWN_SENSE_EX_COLUMNS
    columns: ClassVar[tuple[str, ...]] = PLWN_ENTRY_COLUMNS
    summary_key: ClassVar[str] = PLWN_ENTRIES_KEY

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
        kept: dict[str, None] = {}
        for text in texts:
            cleaned = clean_text(text)
            if _is_placeholder_example(cleaned):
                self._defer(
                    stack,
                    "sense_examples",
                    (sense_id, escape(text), PLACEHOLDER_EXAMPLE_REASON),
                    sampled=sampled,
                    key=key,
                )
            elif cleaned in kept:
                self.duplicate_examples += 1
            else:
                kept[cleaned] = None
        return list(kept)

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
        (position, written_form, pos), senses = extract_plwn_entry(row)
        headword = clean_text(unescape(written_form))
        self.state.entry_forms.append(headword)
        self.state.entry_pos.append(unescape(pos))
        if {int(position), len(self.state.entry_pos)} != {row_num}:
            msg = f"Entry {position} is not in row {len(self.state.entry_pos)}"
            raise ValueError(msg)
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
