"""Functions of the ``lifted_tables`` stage."""

import json
from dataclasses import dataclass, field
from pathlib import PurePath
from typing import TYPE_CHECKING, Any, NoReturn

from polmorfex.pipeline.lifted_tables.constants import (
    DEPTHS_KEY,
    ESCAPED_KEY,
    FEATURE_SEPARATOR,
    FEATURES_KEY,
    GROUP_SEPARATOR,
    KORBA_ATTRIBUTES,
    KORBA_CHILDREN,
    LABEL_VALUES,
    LABELLED_KEY,
    LISTS_KEY,
    NULLABLE_KEY,
    OBJECTS_KEY,
    OBSERVATORIUM_LABELS,
    OBSERVATORIUM_SKIP,
    PLWN_RELATION_ATTRIBUTES,
    PLWN_SENSE_ATTRIBUTES,
    SEPARATOR,
    UD_FEATURES,
)
from polmorfex.pipeline.lifted_tables.kaikki_keys import (
    KAIKKI_EN_DROP,
    KAIKKI_EN_LISTS,
    KAIKKI_EN_SKIP,
    KAIKKI_PL_DROP,
    KAIKKI_PL_LISTS,
    KAIKKI_PL_SKIP,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from polmorfex.pipeline.types import Keys, Splitter


def json_text(value: object) -> str:
    """Return ``value`` as compact JSON text."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def refuse(value: object) -> NoReturn:
    """Refuse a value that the columns would not keep."""
    msg = f"JSON value has content outside the columns: {value}"
    raise ValueError(msg)


def escape(value: str) -> str:
    """Escape ``value`` for a tab-separated cell."""
    return json.dumps(value, ensure_ascii=False)[1:-1]


def unescape(value: str) -> str:
    """Undo the escaping done by ``escape``."""
    if "\\" in value:
        decoded: str = json.loads(f'"{value}"')
        return decoded
    return value


def part(name: str, key: str) -> str:
    """Return the name of the column of ``key`` of ``name``."""
    return f"{name}{SEPARATOR}{key}"


@dataclass(frozen=True, slots=True)
class Lift:
    """The dropped columns and the lifted keys of one source."""

    drop: frozenset[str] = frozenset()
    lists: Keys = field(default_factory=dict)
    objects: Keys = field(default_factory=dict)
    escaped: frozenset[str] = frozenset()
    skip: Keys = field(default_factory=dict)
    features: Keys = field(default_factory=dict)
    labelled: Keys = field(default_factory=dict)
    # The lists of lists of objects (the children of the children of an
    # XML element), by the number of levels of lists.
    depths: dict[str, int] = field(default_factory=dict)
    # The lists whose objects may be missing (``null``).
    nullable: frozenset[str] = frozenset()
    # The lifts of the tables of a source, by the name of the table.
    tables: dict[str, Lift] = field(default_factory=dict)

    def keys_of(self, name: str) -> tuple[str, ...] | None:
        """Return the keys lifted from the column ``name``, if any."""
        return (
            self.lists.get(name)
            or self.objects.get(name)
            or self.features.get(name)
            or self.labelled.get(name)
        )

    def leaves_of(self, name: str) -> list[str]:
        """Return the columns that ``name`` ends up as."""
        keys = self.keys_of(name)
        if keys is None:
            return [name]
        if name in self.labelled:
            skipped = self.skip.get(name, ())
            return [
                part(part(name, label), value)
                for label in keys
                for value in LABEL_VALUES
                if f"{label}{SEPARATOR}{value}" not in skipped
            ]
        return [
            leaf for key in keys for leaf in self.leaves_of(part(name, key))
        ]

    def columns_of(self, original: Sequence[str]) -> list[str]:
        """Return the columns of the table made from ``original``."""
        return [
            leaf
            for name in original
            if name not in self.drop
            for leaf in self.leaves_of(name)
        ]

    def json_columns_of(
        self, original: Sequence[str], json_columns: Sequence[str]
    ) -> list[str]:
        """Return the columns of the table whose cells are JSON."""
        lifted = (
            self.lists.keys()
            | self.objects.keys()
            | self.features.keys()
            | self.labelled.keys()
        )
        keep = {name for name in json_columns if name not in lifted}
        keep.update(
            leaf
            for name in original
            if name not in self.drop and self.keys_of(name)
            for leaf in self.leaves_of(name)
        )
        return [name for name in self.columns_of(original) if name in keep]

    def describe(self, original: Sequence[str]) -> dict[str, Any]:
        """Return the lifted columns of a table, for Stage 00c."""

        def present(name: str) -> bool:
            return name.partition(SEPARATOR)[0] in original

        found: dict[str, Any] = {
            LISTS_KEY: {k: v for k, v in self.lists.items() if present(k)},
            DEPTHS_KEY: {k: v for k, v in self.depths.items() if present(k)},
            NULLABLE_KEY: sorted(
                name for name in self.nullable if present(name)
            ),
            OBJECTS_KEY: {k: v for k, v in self.objects.items() if present(k)},
            FEATURES_KEY: {
                k: v for k, v in self.features.items() if present(k)
            },
            LABELLED_KEY: {
                k: v for k, v in self.labelled.items() if present(k)
            },
            ESCAPED_KEY: sorted(self.escaped & set(original)),
        }
        return {key: value for key, value in found.items() if value}

    def split_cells(self, cells: dict[str, str]) -> dict[str, str]:
        """Return the cells of a Stage 00a row as the columns of 00b."""
        row: dict[str, str] = {}
        for name, cell in cells.items():
            if name not in self.drop:
                self.spread(name, cell, row)
        return row

    def spread_list(self, name: str, cell: str, row: dict[str, str]) -> None:
        """Spread the objects of a list column over its key columns."""
        keys = self.lists[name]
        if not cell:
            row.update({part(name, key): "" for key in keys})
            return
        objects = json.loads(cell)
        depth = self.depths.get(name, 1)
        allowed = {*keys, *self.skip.get(name, ())}
        check_objects(objects, allowed, depth, nullable=name in self.nullable)
        for key in keys:
            row[part(name, key)] = json_text(pick(objects, key, depth))

    def spread(
        self,
        name: str,
        cell: str,
        row: dict[str, str],
        *,
        nested: bool = False,
    ) -> None:
        """Put the cell of ``name`` in ``row``, lifting its keys.

        A ``nested`` object (itself a key of a lifted column) may be
        missing, which leaves its key columns empty.
        """
        found: dict[str, str] = {}
        if name in self.lists:
            self.spread_list(name, cell, found)
        elif name in self.labelled:
            skipped = self.skip.get(name, ())
            spread_labelled(name, cell, self.labelled[name], skipped, found)
        elif name in self.features:
            keys = self.features[name]
            if nested and not cell:
                found = dict.fromkeys((part(name, key) for key in keys), "")
            else:
                spread_features(name, cell, keys, found)
        elif name in self.objects:
            keys = self.objects[name]
            if nested and not cell:
                found = dict.fromkeys((part(name, key) for key in keys), "")
            else:
                text = unescape(cell) if name in self.escaped else cell
                skipped = self.skip.get(name, ())
                spread_object(name, text, keys, skipped, found)
        else:
            row[name] = cell
            return
        for column, value in found.items():
            self.spread(column, value, row, nested=True)


def check_objects(
    value: object,
    allowed: set[str],
    depth: int,
    *,
    nullable: bool,
) -> None:
    """Refuse the objects of a list that the columns would not keep.

    The items of a list that is ``depth`` levels deep are lists, or
    ``null`` where an element has no such list. The objects at the
    bottom may be ``null`` if the list is ``nullable``.
    """
    if depth == 0:
        if value is None and nullable:
            return
        if (
            not isinstance(value, dict)
            or not value.keys() <= allowed
            or None in value.values()
        ):
            refuse(value)
        return
    if not isinstance(value, list):
        refuse(value)
    for item in value:
        if item is not None or depth == 1:
            check_objects(item, allowed, depth - 1, nullable=nullable)


def pick(value: object, key: str, depth: int) -> object:
    """Return the values of ``key`` in the objects of ``value``."""
    if depth == 0:
        return value.get(key) if isinstance(value, dict) else None
    if not isinstance(value, list):
        return None
    return [pick(item, key, depth - 1) for item in value]


def check_labelled(
    item: object, labels: tuple[str, ...], seen: set[str]
) -> None:
    """Refuse a labelled object that the columns would not keep."""
    if (
        not isinstance(item, dict)
        or not isinstance(item.get("label"), str)
        or item["label"] not in labels
        or item["label"] in seen
        or not item.keys() <= {"label", *LABEL_VALUES}
        or not item.keys() & set(LABEL_VALUES)
        or None in item.values()
    ):
        refuse(item)


def spread_labelled(
    name: str,
    cell: str,
    labels: tuple[str, ...],
    skipped: tuple[str, ...],
    row: dict[str, str],
) -> None:
    """Spread the labelled objects of a column over its columns.

    The ``label.value`` pairs in ``skipped`` are accepted, not kept.
    """
    for label in labels:
        for value in LABEL_VALUES:
            if f"{label}{SEPARATOR}{value}" not in skipped:
                row[part(part(name, label), value)] = ""
    if not cell:
        return
    try:
        items = json.loads(cell)
    except json.JSONDecodeError:
        refuse(cell)
    if not isinstance(items, list) or not items:
        refuse(items)
    seen: set[str] = set()
    for item in items:
        check_labelled(item, labels, seen)
        seen.add(item["label"])
        for value in LABEL_VALUES:
            column = part(part(name, item["label"]), value)
            if value in item and column in row:
                row[column] = json_text(item[value])


def spread_features(
    name: str, cell: str, keys: tuple[str, ...], row: dict[str, str]
) -> None:
    """Spread a feature string over the columns of its features."""
    try:
        text = json.loads(cell)
    except json.JSONDecodeError:
        refuse(cell)
    if not isinstance(text, str):
        refuse(text)
    groups = []
    for group in text.split(GROUP_SEPARATOR):
        found: dict[str, str] = {}
        for item in group.split(FEATURE_SEPARATOR) if group else []:
            key, equals, value = item.partition("=")
            last = max(map(keys.index, found), default=-1)
            if (
                not equals
                or not value
                or key not in keys
                or key in found
                or keys.index(key) < last
            ):
                refuse(text)
            found[key] = value
        groups.append(found)
    for key in keys:
        row[part(name, key)] = json_text([group.get(key) for group in groups])


def spread_object(
    name: str,
    cell: str,
    keys: tuple[str, ...],
    skipped: tuple[str, ...],
    row: dict[str, str],
) -> None:
    """Spread the keys of one object column over its key columns."""
    try:
        item = json.loads(cell)
    except json.JSONDecodeError:
        refuse(cell)
    if (
        not isinstance(item, dict)
        or not item.keys() <= {*keys, *skipped}
        or None in item.values()
    ):
        refuse(item)
    for key in keys:
        row[part(name, key)] = json_text(item[key]) if key in item else ""


def original_columns(
    columns: Sequence[str], lifted: Mapping[str, Sequence[str]]
) -> list[str]:
    """Return the columns that ``columns`` were made from."""
    return list(
        dict.fromkeys(
            prefix if prefix in lifted and key else name
            for name in columns
            for prefix, _, key in [name.partition(SEPARATOR)]
        )
    )


def lifted_columns(summary: Mapping[str, Any]) -> dict[str, Sequence[str]]:
    """Return the lifted columns named by the summary of a table."""
    return {
        **summary.get(LISTS_KEY, {}),
        **summary.get(OBJECTS_KEY, {}),
        **summary.get(FEATURES_KEY, {}),
        **summary.get(LABELLED_KEY, {}),
    }


def join_cells(
    cells: dict[str, str], names: Sequence[str], summary: Mapping[str, Any]
) -> dict[str, str]:
    """Rebuild the lifted columns ``names`` from their key columns."""
    return {name: join_column(cells, name, summary) for name in names}


def join_column(
    cells: dict[str, str],
    name: str,
    summary: Mapping[str, Any],
    *,
    nested: bool = False,
) -> str:
    """Rebuild the column ``name``, its lifted levels first.

    A ``nested`` object without any key is missing, so it is an empty
    cell (the object ``{}`` is not told apart from a missing one).
    """
    lists: Mapping[str, Sequence[str]] = summary.get(LISTS_KEY, {})
    objects: Mapping[str, Sequence[str]] = summary.get(OBJECTS_KEY, {})
    features: Mapping[str, Sequence[str]] = summary.get(FEATURES_KEY, {})
    labelled: Mapping[str, Sequence[str]] = summary.get(LABELLED_KEY, {})
    if name in labelled:
        return join_labelled(cells, name, labelled[name])
    keys = lists.get(name) or objects.get(name) or features.get(name)
    if keys is None:
        return cells[name]
    parts = {
        column: join_column(cells, column, summary, nested=True)
        for column in (part(name, key) for key in keys)
    }
    if name in features:
        return join_features(parts, name, keys, nested=nested)
    if name in lists:
        return join_list(
            parts,
            name,
            keys,
            depth=summary.get(DEPTHS_KEY, {}).get(name, 1),
            nullable=name in summary.get(NULLABLE_KEY, ()),
        )
    text = join_object(parts, name, keys)
    if nested and text == "{}":
        return ""
    return escape(text) if name in summary.get(ESCAPED_KEY, ()) else text


def join_labelled(
    cells: dict[str, str], name: str, labels: Sequence[str]
) -> str:
    """Rebuild the labelled objects, in the order of the labels."""
    items = []
    for label in labels:
        item: dict[str, Any] = {"label": label}
        for value in LABEL_VALUES:
            # A column that is not kept is missing, as is its text.
            cell = cells.get(part(part(name, label), value), "")
            if cell:
                item[value] = json.loads(cell)
        if len(item) > 1:
            items.append(item)
    return json_text(items) if items else ""


def join_features(
    cells: dict[str, str],
    name: str,
    keys: Sequence[str],
    *,
    nested: bool = False,
) -> str:
    """Rebuild a feature string from the lists of its features."""
    values: dict[str, Any] = {
        key: json.loads(cells[part(name, key)] or "null") for key in keys
    }
    if all(items is None for items in values.values()):
        return "" if nested else json_text("")
    count = len(next(v for v in values.values() if v is not None))
    return json_text(
        GROUP_SEPARATOR.join(
            FEATURE_SEPARATOR.join(
                f"{key}={items[index]}"
                for key, items in values.items()
                if items[index] is not None
            )
            for index in range(count)
        )
    )


def build(values: Mapping[str, Any], depth: int, *, nullable: bool) -> object:
    """Rebuild objects nested ``depth`` levels deep from their keys."""
    if depth == 0:
        item = {key: v for key, v in values.items() if v is not None}
        return item or None if nullable else item
    lists = [v for v in values.values() if v is not None]
    if not lists:
        return None
    return [
        build(
            {key: v[index] if v else None for key, v in values.items()},
            depth - 1,
            nullable=nullable,
        )
        for index in range(len(lists[0]))
    ]


def join_list(
    cells: dict[str, str],
    name: str,
    keys: Sequence[str],
    *,
    depth: int = 1,
    nullable: bool = False,
) -> str:
    """Rebuild a list of objects from the lists of its keys."""
    values: dict[str, Any] = {
        key: json.loads(cells[part(name, key)] or "null") for key in keys
    }
    objects = build(values, depth, nullable=nullable)
    return "" if objects is None else json_text(objects)


def join_object(cells: dict[str, str], name: str, keys: Sequence[str]) -> str:
    """Rebuild an object from the columns of its keys."""
    return json_text(
        {
            key: json.loads(cells[part(name, key)])
            for key in keys
            if cells[part(name, key)]
        }
    )


def kept_keys(lists: Keys, skip: Keys, drop: frozenset[str]) -> Keys:
    """Return the keys of ``lists`` that stay after skip and drop."""
    return {
        name: tuple(key for key in keys if key not in skip.get(name, ()))
        for name, keys in lists.items()
        if name not in drop
    }


LIFTS = {
    "kaikki_enwiktionary": Lift(
        KAIKKI_EN_DROP,
        kept_keys(KAIKKI_EN_LISTS, KAIKKI_EN_SKIP, KAIKKI_EN_DROP),
        skip=KAIKKI_EN_SKIP,
    ),
    "kaikki_plwiktionary": Lift(
        KAIKKI_PL_DROP,
        kept_keys(KAIKKI_PL_LISTS, KAIKKI_PL_SKIP, KAIKKI_PL_DROP),
        skip=KAIKKI_PL_SKIP,
    ),
    "korba": Lift(
        frozenset({"node_path", "tag"}),
        lists={"record.children": KORBA_CHILDREN},
        objects={
            "record": ("attributes", "children"),
            "record.attributes": KORBA_ATTRIBUTES,
        },
        skip={"record": ("tag", "text", "tail")},
    ),
    "plwordnet": Lift(
        tables={
            # The lemma is in ``written_form`` and ``part_of_speech``,
            # and the senses and their relations are in the children.
            "lexical_entries": Lift(
                lists={
                    "record.children": ("tag", "attributes", "children"),
                    "record.children.attributes": PLWN_SENSE_ATTRIBUTES,
                    "record.children.children": ("tag", "attributes", "text"),
                    "record.children.children.attributes": (
                        PLWN_RELATION_ATTRIBUTES
                    ),
                },
                objects={"record": ("children",)},
                skip={
                    "record": ("tag", "attributes", "text", "tail"),
                    "record.children": ("text", "tail"),
                    "record.children.attributes": (
                        "writtenForm",
                        "partOfSpeech",
                    ),
                    "record.children.children": ("tail",),
                },
                depths={
                    "record.children.children": 2,
                    "record.children.children.attributes": 2,
                },
                nullable=frozenset(
                    {
                        "record.children.attributes",
                        "record.children.children.attributes",
                    }
                ),
            ),
            # The definitions, examples and relations of a synset.
            "synsets": Lift(
                lists={
                    "record.children": ("tag", "attributes", "text"),
                    "record.children.attributes": PLWN_RELATION_ATTRIBUTES,
                },
                objects={
                    "record": ("attributes", "children"),
                    "record.attributes": ("ili", "partOfSpeech"),
                },
                skip={
                    "record": ("tag", "text", "tail"),
                    "record.attributes": ("id",),
                    "record.children": ("tail",),
                },
                nullable=frozenset({"record.children.attributes"}),
            ),
        }
    ),
    "polish_wfn": Lift(frozenset({"field_3", "field_4"})),
    "wiktionary_prefixes": Lift(frozenset({"revid_en", "revid_pl"})),
    "wiktionary_suffixes": Lift(frozenset({"revid_en", "revid_pl"})),
    "unisegments_metamorphosis": Lift(
        objects={"annotation_json": ("UD_feats", "segmentation")},
        escaped=frozenset({"annotation_json"}),
        skip={"annotation_json": ("PPM", "annot_name")},
        features={"annotation_json.UD_feats": UD_FEATURES},
    ),
    "nkjp1m": Lift(
        frozenset({"nkjp_ids", "nkjp_par", "nkjp_sent", "nkjp_text", "split"})
    ),
    "obserwatorium_uw": Lift(
        frozenset({"id", "lookup_url", "url", "headword_source"}),
        {"senses": ("tags", "fields"), "tags": ("label",)},
        skip={"fields": OBSERVATORIUM_SKIP},
        labelled={"fields": OBSERVATORIUM_LABELS},
    ),
}


def lift_of(source: str, path: str = "") -> Lift:
    """Return the lift of the table at ``path`` of ``source``."""
    lift = LIFTS[source]
    return lift.tables.get(PurePath(path).stem, lift)


def splitter(source: str, path: str = "") -> Splitter:
    """Return the function that splits the rows of a table."""
    return lift_of(source, path).split_cells
