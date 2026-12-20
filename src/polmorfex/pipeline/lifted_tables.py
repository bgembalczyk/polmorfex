"""Stage 00b tables whose JSON keys are columns of their own.

A source listed in ``LIFTS`` has other columns in Stage 00b than in
Stage 00a: some columns are dropped, and the keys of the JSON in others
become columns named ``column.key``. Two kinds of columns are lifted:

* a list of objects, such as ``forms``: ``[{"form": "kota"}, ...]``.
  Each key gets a column with the list of its values, one for each
  object (``null`` where the object has no such key).
* an object, such as the KORBA ``record``, which every row has. Each
  key gets a column with its value (an empty cell where the object has
  no such key, so ``{}`` has only empty cells). Such a column of Stage
  00a may hold the JSON as escaped text (``escaped``).

* a feature string, such as the UD features ``Case=Nom|Number=Sing``,
  whose groups (one for each token) are told apart by ``||``. Each
  feature gets a column with the list of its values, one for each group
  (``null`` where the group lacks it). The features must come in the
  order of the listed keys, so that the string can be put back.

* a list of labelled objects, such as the fields of an entry of the
  Observatory dictionary: ``[{"label": "Wymowa", "text": ..., "html":
  ...}]``. Each listed label gets the columns ``column.label.text`` and
  ``column.label.html``, empty where the entry has no such label. The
  order of the objects is not kept, a label occurs once, and a label
  that is not listed is refused.

A key column may be lifted again when its name is listed too (KORBA:
``record`` gives ``record.attributes``, which gives
``record.attributes.corresp``). Anything below a listed level stays
JSON. The order of the keys inside an object is not kept. A key that is
neither listed nor in ``skip`` (keys of an object or of the objects of
a list that are accepted but not kept), or a ``null`` value, is
refused. ``describe`` gives what Stage 00c needs to
join the columns back, innermost first.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, NoReturn

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

SEPARATOR = "."
GROUP_SEPARATOR = "||"
FEATURE_SEPARATOR = "|"
LISTS_KEY = "list_columns"
OBJECTS_KEY = "object_columns"
FEATURES_KEY = "feature_columns"
LABELLED_KEY = "labelled_columns"
LABEL_VALUES = ("text", "html")
ESCAPED_KEY = "escaped_columns"

type Keys = dict[str, tuple[str, ...]]
type Splitter = Callable[[dict[str, str]], dict[str, str]]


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
            skipped = self.skip.get(name, ())
            spread_list(name, cell, self.lists[name], skipped, found)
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


def spread_list(
    name: str,
    cell: str,
    keys: tuple[str, ...],
    skipped: tuple[str, ...],
    row: dict[str, str],
) -> None:
    """Spread the objects of one list column over its key columns."""
    if not cell:
        row.update({part(name, key): "" for key in keys})
        return
    objects = json.loads(cell)
    if not isinstance(objects, list):
        refuse(objects)
    for item in objects:
        if (
            not isinstance(item, dict)
            or not item.keys() <= {*keys, *skipped}
            or None in item.values()
        ):
            refuse(item)
    for key in keys:
        row[part(name, key)] = json_text([item.get(key) for item in objects])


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
        return join_list(parts, name, keys)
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


def join_list(cells: dict[str, str], name: str, keys: Sequence[str]) -> str:
    """Rebuild a list of objects from the lists of its keys."""
    values: dict[str, Any] = {
        key: json.loads(cells[part(name, key)] or "null") for key in keys
    }
    if all(items is None for items in values.values()):
        return ""
    count = len(next(v for v in values.values() if v is not None))
    return json_text(
        [
            {
                key: items[index]
                for key, items in values.items()
                if items[index] is not None
            }
            for index in range(count)
        ]
    )


def join_object(cells: dict[str, str], name: str, keys: Sequence[str]) -> str:
    """Rebuild an object from the columns of its keys."""
    return json_text(
        {
            key: json.loads(cells[part(name, key)])
            for key in keys
            if cells[part(name, key)]
        }
    )


XML_NS = "{http://www.w3.org/XML/1998/namespace}"
NKJP_NS = "{http://www.nkjp.pl/ns/1.0}"
KORBA_ATTRIBUTES = (
    f"{XML_NS}id",
    "corresp",
    f"{NKJP_NS}nps",
    f"{NKJP_NS}rejected",
    f"{NKJP_NS}manual",
    "n",
    "type",
)
KORBA_CHILDREN = ("tag", "attributes", "text", "tail", "children")

OBSERVATORIUM_LABELS = (
    "Hasło opublikowane",
    "Opracowanie hasła",
    "Zgłoszenie hasła",
    "Hasło zgłoszone",
    "Odsyłacze",
    "Informacje dodatkowe",
    "Informacja o pochodzeniu jednostki",
    "Hasło zaktualizowane",
    "Aktualizacja hasła",
    "Informacje pozajęzykowe",
    "Informacja o rodzimości/obcości jednostki",
    "Informacja słowotwórcza",
    "Wymowa",
    "Warianty",
    "Informacja o przyczynie umieszczenia jednostki w słowniku",
    "Informacja gramatyczna",
    "Informacja o wartościowaniu",
    "Informacja o typie kontaktu",
    "Informacja frazeologiczna",
    "Informacja o wartości ekspresywnej jednostki",
    "Kolokacje",
    "Przykłady użycia",
)

# The columns ``label.value`` of the fields that are accepted but not
# kept, as Stage 00c reads only the headword.
OBSERVATORIUM_SKIP = tuple(
    f"{label}.text"
    for label in (
        "Hasło opublikowane",
        "Opracowanie hasła",
        "Zgłoszenie hasła",
        "Hasło zgłoszone",
        "Hasło zaktualizowane",
        "Aktualizacja hasła",
        "Wymowa",
        "Informacja o wartościowaniu",
        "Informacja o typie kontaktu",
        "Kolokacje",
        "Przykłady użycia",
    )
)

UD_FEATURES = (
    "AdpType",
    "Animacy",
    "Aspect",
    "Case",
    "Clitic",
    "ConjType",
    "Degree",
    "Gender",
    "Mood",
    "Number",
    "Number[psor]",
    "NumForm",
    "NumType",
    "Person",
    "Poss",
    "PrepCase",
    "PronType",
    "Tense",
    "Variant",
    "VerbForm",
    "VerbType",
    "Voice",
)

KAIKKI_EN_LISTS: Keys = {
    "antonyms": ("word", "source", "tags"),
    "categories": (
        "name",
        "kind",
        "parents",
        "source",
        "orig",
        "langcode",
        "_dis",
    ),
    "coordinate_terms": ("word", "_dis1", "sense", "english", "translation"),
    "derived": (
        "tags",
        "word",
        "_dis1",
        "sense",
        "english",
        "translation",
        "roman",
        "alt",
    ),
    "descendants": (
        "lang",
        "lang_code",
        "word",
        "raw_tags",
        "roman",
        "descendants",
        "sense",
        "tags",
    ),
    "etymology_templates": ("name", "args", "expansion"),
    "forms": (
        "form",
        "source",
        "tags",
        "links",
        "head_nr",
        "roman",
        "raw_tags",
    ),
    "head_templates": ("name", "args", "expansion"),
    "hypernyms": ("word", "source", "_dis1"),
    "hyphenations": ("parts",),
    "hyponyms": ("word", "source", "_dis1"),
    "inflection_templates": ("name", "args"),
    "info_templates": ("args", "name", "extra_data", "expansion"),
    "meronyms": ("word", "source", "_dis1", "sense", "english", "translation"),
    "related": (
        "tags",
        "word",
        "_dis1",
        "sense",
        "english",
        "translation",
        "source",
        "roman",
    ),
    "senses": (
        "links",
        "glosses",
        "tags",
        "id",
        "synonyms",
        "antonyms",
        "derived",
        "categories",
        "topics",
        "raw_glosses",
        "qualifier",
        "wikipedia",
        "related",
        "examples",
        "coordinate_terms",
        "form_of",
        "alt_of",
        "info_templates",
        "raw_tags",
        "senseid",
        "wikidata",
        "hypernyms",
        "attestations",
        "head_nr",
        "hyponyms",
        "holonyms",
        "meronyms",
        "taxonomic",
    ),
    "sounds": (
        "ipa",
        "rhymes",
        "tags",
        "note",
        "homophone",
        "other",
        "audio",
        "ogg_url",
        "mp3_url",
    ),
    "synonyms": ("word", "source", "_dis1", "tags", "english", "translation"),
}
KAIKKI_PL_LISTS: Keys = {
    "antonyms": ("word", "sense_index", "tags", "topics", "raw_tags"),
    "categories": ("name", "kind", "parents", "source", "orig"),
    "forms": ("form", "tags", "sense_index", "raw_tags"),
    "holonyms": ("word", "sense_index", "tags", "topics"),
    "hypernyms": ("word", "sense_index", "topics", "tags", "raw_tags"),
    "hyphenations": ("parts",),
    "hyponyms": ("word", "sense_index", "tags", "raw_tags", "topics"),
    "meronyms": ("word", "sense_index", "tags", "topics", "raw_tags"),
    "related": (
        "word",
        "sense_index",
        "tags",
        "translation",
        "raw_tags",
        "topics",
    ),
    "senses": (
        "glosses",
        "sense_index",
        "examples",
        "id",
        "topics",
        "notes",
        "raw_tags",
        "tags",
        "form_of",
        "categories",
        "attestations",
    ),
    "sounds": (
        "ipa",
        "tags",
        "audio",
        "ogg_url",
        "mp3_url",
        "wav_url",
        "homophone",
        "oga_url",
        "sense_index",
    ),
    "synonyms": (
        "word",
        "sense_index",
        "tags",
        "topics",
        "raw_tags",
        "translation",
    ),
}
# The keys of the lists of Kaikki that Stage 00c does not read. Of the
# lists of related words it reads only the ``word``.
KAIKKI_EN_SKIP: Keys = {
    "antonyms": ("source", "tags"),
    "categories": (
        "kind",
        "parents",
        "source",
        "orig",
        "langcode",
        "_dis",
    ),
    "derived": ("_dis1", "sense", "english", "translation", "roman", "alt"),
    "etymology_templates": ("expansion",),
    "forms": ("links", "head_nr", "roman"),
    "head_templates": ("expansion",),
    "hypernyms": ("source", "_dis1"),
    "hyponyms": ("source", "_dis1"),
    "related": (
        "_dis1",
        "sense",
        "english",
        "translation",
        "source",
        "roman",
    ),
    "senses": (
        "links",
        "id",
        "raw_glosses",
        "qualifier",
        "wikipedia",
        "coordinate_terms",
        "info_templates",
        "senseid",
        "wikidata",
        "attestations",
        "head_nr",
        "holonyms",
        "meronyms",
        "taxonomic",
        "examples",
        "topics",
    ),
    "synonyms": ("source", "_dis1", "tags", "english", "translation"),
}
KAIKKI_PL_SKIP: Keys = {
    "antonyms": ("sense_index", "tags", "topics", "raw_tags"),
    "hypernyms": ("sense_index", "topics", "tags", "raw_tags"),
    "hyponyms": ("sense_index", "tags", "raw_tags", "topics"),
    "related": ("translation", "topics"),
    "senses": ("examples", "topics", "notes", "id", "attestations"),
    "synonyms": ("sense_index", "tags", "topics", "raw_tags", "translation"),
}
KAIKKI_EN_DROP = frozenset(
    {
        "lang",
        "lang_code",
        "wikipedia",
        "meronyms",
        "coordinate_terms",
        "descendants",
        "etymology_links",
        "etymology_number",
        "hyphenation",
        "hyphenations",
        "info_templates",
        "original_title",
        "sounds",
        "source",
    }
)
KAIKKI_PL_DROP = frozenset(
    {
        "lang",
        "lang_code",
        "proverbs",
        "translations",
        "holonyms",
        "meronyms",
        "categories",
        "hyphenations",
        "sounds",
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


def splitter(source: str) -> Splitter:
    """Return the function that splits the rows of ``source``."""
    return LIFTS[source].split_cells
