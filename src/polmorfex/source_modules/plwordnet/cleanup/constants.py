"""Constants of the plWordNet cleanup code."""

import re

from polmorfex.pipeline.singleton_lists.constants import DEFER_REASON_COLUMN
from polmorfex.source_modules.plwordnet.constants import PLWN_DC

PLWN_DC_TYPE_KEY = f"{PLWN_DC}type"
PLWN_DC_DESC_KEY = f"{PLWN_DC}description"
PLWN_DC_ID_KEY = f"{PLWN_DC}identifier"
PLWN_DC_REL_KEY = f"{PLWN_DC}relation"
# The attributes of a relation, in the order of ``PlwnRelation``.
PLWN_RELATION_KEYS: tuple[str, ...] = (
    "target",
    "relType",
    "note",
    PLWN_DC_DESC_KEY,
    PLWN_DC_ID_KEY,
    PLWN_DC_REL_KEY,
    PLWN_DC_TYPE_KEY,
)
PLWN_NOTE_PREFIX = "Export compatibility: "
# The type "męskość", from a feminine name to a masculine one.
MASCULINE = "other:plwn:3587"
REVERSED_RELATION_REASON = "reversed_relation"
ANTONYM_IN_SYNSET_REASON = "antonym_in_synset"
ANTONYM_ACROSS_POS_REASON = "antonym_across_parts_of_speech"
# Relation types whose every relation has an inverse of the other type,
# with the same number.
PLWN_INVERSES: dict[str, str] = {
    "hyponym": "hypernym",
    "instance_hyponym": "instance_hypernym",
    "holonym": "meronym",
    "holo_member": "mero_member",
    "holo_part": "mero_part",
    "holo_substance": "mero_substance",
    "holo_location": "mero_location",
    "holo_portion": "mero_portion",
    "involved": "role",
    "involved_agent": "agent",
    "involved_patient": "patient",
    "involved_instrument": "instrument",
    "involved_location": "location",
    "involved_result": "result",
    "state_of": "be_in_state",
    "is_caused_by": "causes",
    "simple_aspect_ip": "simple_aspect_pi",
    "secondary_aspect_ip": "secondary_aspect_pi",
    "has_diminutive": "diminutive",
    "has_augmentative": "augmentative",
    "has_feminine": "feminine",
    "has_young": "young",
}
ANY_INVERSE = PLWN_INVERSES | {
    kept: dropped for dropped, kept in PLWN_INVERSES.items()
}
# Thousands of ``also`` relations have no inverse. They are stored under
# this key, which has the ``relType`` of ``also``.
PLWN_ALSO = "also"
PLWN_ONE_WAY_ALSO = "also:one_way"
PLWN_SYMMETRIC_RELATIONS = frozenset(
    {
        PLWN_ALSO,
        "eq_synonym",
        "attribute",
        "derivation",
        "similar",
        "anto_gradable",
        "anto_simple",
        "anto_converse",
        "other:plwn:19",
        "other:plwn:3492",
        "other:plwn:3493",
        "other:plwn:3494",
    }
)

# Almost every identifier is a UUID that ends in one of these. It is
# stored as its first eight characters and the mark of the ending.
PLWN_ID_SUFFIXES: dict[str, str] = {
    "": "-aac4-11ed-aae5-0242ac130002",
    "+": "-aac5-11ed-aae5-0242ac130002",
}
ID_HEAD = 8

PLWN_SYNSET_PREFIX = "plwn-syn-"
PLWN_UNIT_PREFIX = "plwn-unt-"
# A definition cut to "og.", with the rest of a tag, or with a stray
# mark before its text.
MALFORMED_DEFINITION = re.compile(r"^og\.$|<as[0-9A-F]{3}>|^[$.:] ")
SPACE_RUN = re.compile("[ \u00a0]+")
TWO_LETTERS = re.compile(r"[^\W\d_]{2}")
# The longest example of small letters which is a code, not a phrase.
CODE_LENGTH = 4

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
# The columns of the relation-type table, in the order of the fields
# of ``RelationType``; written as literals because ``relation_type``
# imports these constants.
PLWN_REL_TYPE_COLUMNS: tuple[str, ...] = (
    "relation",
    "rel_type",
    "dc_type",
    "dc_identifier",
    "dc_description",
    "inverse",
)

PLWN_SOURCE = "plwordnet"
EXPORT_COMPATIBILITY_REASON = "export_compatibility"
MALFORMED_DEFINITION_REASON = "malformed_definition"
SYNONYM_DEFINITION_REASON = "synonym_as_definition"
PLACEHOLDER_EXAMPLE_REASON = "placeholder_example"
DEFERRED_RELATION_COLUMNS = (
    "source_id",
    "target_id",
    "rel_type",
    "note",
    "dc_description",
    "dc_identifier",
    "dc_relation",
    "dc_type",
    DEFER_REASON_COLUMN,
)
# The columns of each table of deferred elements.
DEFERRED_TABLES = {
    "sense_examples": ("sense_id", "text", DEFER_REASON_COLUMN),
}
RELATION_WITH_IDENTIFIER_REASON = "relation_with_identifier"
DEFERRED_ENDPOINT_REASON = "deferred_endpoint"
REPEATED_EXAMPLE_REASON = "repeated_text"
DEFERRED_SYNSET_REASON = "deferred_synset"
DEFERRED_SENSE_COLUMNS = ("sense_id", "synset_id", DEFER_REASON_COLUMN)
PLWN_POS_COLUMNS: tuple[str, ...] = ("synset_row", "part_of_speech")

__all__ = [
    "ANTONYM_ACROSS_POS_REASON",
    "ANTONYM_IN_SYNSET_REASON",
    "ANY_INVERSE",
    "CODE_LENGTH",
    "DEFERRED_ENDPOINT_REASON",
    "DEFERRED_RELATION_COLUMNS",
    "DEFERRED_SENSE_COLUMNS",
    "DEFERRED_SYNSET_REASON",
    "DEFERRED_TABLES",
    "EXPORT_COMPATIBILITY_REASON",
    "ID_HEAD",
    "MALFORMED_DEFINITION",
    "MALFORMED_DEFINITION_REASON",
    "MASCULINE",
    "PLWN_ALSO",
    "PLWN_DC_DESC_KEY",
    "PLWN_DC_ID_KEY",
    "PLWN_DC_REL_KEY",
    "PLWN_DC_TYPE_KEY",
    "PLWN_ENTRIES_KEY",
    "PLWN_ENTRY_COLUMNS",
    "PLWN_ENTRY_SOURCE_COLUMNS",
    "PLWN_ID_SUFFIXES",
    "PLWN_INVERSES",
    "PLWN_NOTE_PREFIX",
    "PLWN_ONE_WAY_ALSO",
    "PLWN_POS_COLUMNS",
    "PLWN_RELATION_KEYS",
    "PLWN_REL_TYPE_COLUMNS",
    "PLWN_SENSE_COLUMNS",
    "PLWN_SENSE_EX_COLUMNS",
    "PLWN_SENSE_REL_COLUMNS",
    "PLWN_SOURCE",
    "PLWN_SYNSETS_KEY",
    "PLWN_SYNSET_COLUMNS",
    "PLWN_SYNSET_EX_COLUMNS",
    "PLWN_SYNSET_PREFIX",
    "PLWN_SYNSET_REL_COLUMNS",
    "PLWN_SYNSET_SOURCE_COLUMNS",
    "PLWN_UNIT_PREFIX",
    "RELATION_WITH_IDENTIFIER_REASON",
    "REPEATED_EXAMPLE_REASON",
    "REVERSED_RELATION_REASON",
    "SPACE_RUN",
    "SYNONYM_DEFINITION_REASON",
    "TWO_LETTERS",
]
