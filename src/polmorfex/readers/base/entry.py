"""The shared record of one occurrence of a word."""

import json
from typing import NamedTuple, get_type_hints

from polmorfex.core.io import escape
from polmorfex.core.morphology import canonical_word
from polmorfex.core.nested_values import render_json
from polmorfex.core.types import Inflection, RelationKey  # noqa: TC001

# The import above stays at runtime: ``get_type_hints(Entry)`` in
# ``pipeline/parsed_parquet/constants.py`` resolves ``links`` and
# ``inflection``.


class Feature(NamedTuple):
    """A name and a value: ``Case`` and ``Nom``, say."""

    name: str
    value: str


class Analysis(NamedTuple):
    """One morphological analysis: a lemma bound to its own tag."""

    lemma: str = ""
    homonym: str = ""
    pos: str = ""  # the part of speech as the source writes it
    tag: str = ""  # the whole tag as the source writes it
    coarse_pos: str = ""  # the coarse part of speech of a corpus
    features: tuple[Feature, ...] = ()
    qualifiers: tuple[str, ...] = ()  # the labels as the source writes them
    form: str = ""  # the form it analyzes, if not that of the entry


class Part(NamedTuple):
    """An original segment of a token that was merged from several."""

    text: str
    start: int | None = None  # characters of the merged form
    end: int | None = None
    no_space_after: bool | None = None
    analyses: tuple[Analysis, ...] = ()


class Context(NamedTuple):
    """Where a token stood in a corpus, and how it was spaced."""

    sentence: int | None = None
    position: int | None = None  # of the token in its sentence
    no_space_before: bool | None = None
    no_space_after: bool | None = None


class Morph(NamedTuple):
    """A morph of a manual segmentation, with its characters."""

    text: str
    start: int | None = None
    end: int | None = None
    span: tuple[int, ...] = ()  # the characters, as the source numbers them


class Sense(NamedTuple):
    """A sense of a headword, with what the source says of it."""

    id: str = ""
    number: str = ""  # the number of the sense in its entry
    glosses: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()
    qualifiers: tuple[str, ...] = ()  # the labels as the page writes them
    categories: tuple[str, ...] = ()
    topics: tuple[str, ...] = ()
    sense_ids: tuple[str, ...] = ()
    form_of: tuple[str, ...] = ()
    alt_of: tuple[str, ...] = ()
    examples: tuple[str, ...] = ()
    synset: str = ""
    fields: tuple[Feature, ...] = ()  # labeled notes of the dictionary


class Template(NamedTuple):
    """A template of a page: its kind, name and arguments (as JSON)."""

    kind: str
    name: str
    args: str = ""


class Etymology(NamedTuple):
    """What the source says of the origin of a word."""

    text: str = ""
    links: tuple[Feature, ...] = ()  # the linked text and its target
    languages: tuple[str, ...] = ()


class Relation(NamedTuple):
    """A relation of the word of the row, with direction and sense."""

    word: str
    other: str
    relation: str  # the name used by Stage 02
    source: str = ""  # the name the source gives it
    direction: str = ""  # ``forward``, ``reverse`` or ``symmetric``
    sense: str = ""
    word_id: str = ""
    other_id: str = ""
    tags: tuple[str, ...] = ()


class Node(NamedTuple):
    """The identity of a word in a tree of the source."""

    id: str
    parent: str = ""


class AffixInfo(NamedTuple):
    """An affix of a Wiktionary list, with what the page says of it."""

    name: str
    kind: str = ""  # ``prefix``, ``suffix`` or ``suffix_form``
    variants: tuple[str, ...] = ()
    meaning_en: str = ""
    meaning_pl: str = ""
    languages: tuple[str, ...] = ()
    etymology: str = ""
    examples: tuple[str, ...] = ()
    editions: tuple[str, ...] = ()


class Entry(NamedTuple):
    """One occurrence of a word; empty fields say nothing."""

    form: str
    lemma: str = ""
    pos: str = ""
    name_type: str = ""
    qualifiers: str = ""
    segmentation: str = ""
    affix: str = ""
    token: bool = False  # a running word of a corpus, counted
    formation: str = ""  # base and formants, joined by "+"
    origin: str = ""  # codes of the languages it was borrowed from
    # ``(word, other word, relation)``, which need not name ``form``
    links: tuple[RelationKey, ...] = ()
    # Original groups and annotations used by morphological analysis.
    inflection: Inflection | None = None
    base_pos: str = ""
    # What a source put after ``:`` in a lemma to tell homonyms apart.
    homonym: str = ""
    # Everything below keeps what the fields above flatten or drop.
    analyses: tuple[Analysis, ...] = ()
    parts: tuple[Part, ...] = ()
    context: Context | None = None
    morphs: tuple[Morph, ...] = ()
    senses: tuple[Sense, ...] = ()
    templates: tuple[Template, ...] = ()
    etymology: Etymology | None = None
    relations: tuple[Relation, ...] = ()
    node: Node | None = None
    affix_info: AffixInfo | None = None
    # Labeled notes of a dictionary entry, and its labels.
    fields: tuple[Feature, ...] = ()
    labels: tuple[str, ...] = ()
    # The category and the qualifiers as the source writes them.
    source_category: str = ""
    source_qualifiers: str = ""

    def encode(self, source: str) -> tuple[str, ...]:
        """Encode this entry and its ``source`` as a table row."""
        return (
            *(
                self._encode_field(name, value)
                for name, value in zip(self._fields, self, strict=True)
            ),
            escape(canonical_word(self.form)),
            escape(canonical_word(self.lemma)),
            source,
        )

    @staticmethod
    def _encode_field(name: str, value: object) -> str:
        """Encode one field of an entry as a cell of the sample."""
        if name == "token":
            return "1" if value else "0"
        if name in {"links", "inflection"}:
            return json.dumps(value, ensure_ascii=False) if value else ""
        if name in NESTED:
            return render_json(value)
        return escape(value if isinstance(value, str) else repr(value))

    def sample_key(self) -> str:
        """Return the word deciding whether a row is in the sample.

        Most rows are a word. Those that are not name the word
        they are about, or the affix, or else the identity of a
        node.
        """
        if self.form:
            return self.form
        affix_info = self.affix_info
        if affix_info:
            return affix_info.name
        node = self.node
        keys = (
            *(analysis.form for analysis in self.analyses),
            *(relation.word for relation in self.relations),
            *(link[0] for link in self.links),
            *((node.id,) if node else ()),
        )
        return next(filter(None, keys), "")


# The fields that are not text; those after ``homonym`` are nested.
NESTED = tuple(
    name
    for name in Entry._fields[Entry._fields.index("homonym") + 1 :]
    if get_type_hints(Entry)[name] is not str
)
