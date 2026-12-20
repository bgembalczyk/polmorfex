"""Constants of the ``raw_sources`` stage."""

SAMPLE_MODULUS = 300
LEXICON_DEPTH = 2
LEXICON_RECORD_DEPTH = 3
MORFEUSZ_REQUIRED_COLUMNS = 2
MORFEUSZ_COLUMNS = ("form", "lemma", "tag", "name_category", "qualifier")
HEADERLESS = {
    "morphynet": (
        "source_word",
        "target_word",
        "source_pos",
        "target_pos",
        "morpheme",
        "affix_type",
    ),
    "unisegments_metamorphosis": (
        "form",
        "lemma",
        "upos",
        "segmentation",
        "annotation_json",
    ),
    "sgjp": MORFEUSZ_COLUMNS,
    "polimorf": MORFEUSZ_COLUMNS,
}
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
# Sources whose files are the splits of one dataset: they are exported
# as a single table with a ``split`` column.
SPLIT_SOURCES = frozenset({"nkjp1m", "polish_youth_slang_classification"})
