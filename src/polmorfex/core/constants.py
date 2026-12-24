"""Constants shared by several ``polmorfex`` packages."""

# Placeholder of a table cell that has no value.
EMPTY_CELL = "-"

# Native table schemas shared by the raw_sources export, the Stage
# 00c word adapters and the lexical readers. The UniSegments schema
# includes ``annotation_json`` so one tuple describes the whole row.
UNISEGMENTS_COLUMNS = (
    "form",
    "lemma",
    "upos",
    "segmentation",
    "annotation_json",
)
MORFEUSZ_COLUMNS = ("form", "lemma", "tag", "name_category", "qualifier")

# Sizes and defaults of the stable canary samples.
FULL_SAMPLE_LIMIT = 1000
MAX_SAMPLE_ROWS = 1000
MIN_SAMPLE_ROWS = 100
MAX_SAMPLE_BYTES = 300_000
# One modulus for the samples of every stage: a row is in the sample if
# the hash of its word is divisible by it, so the same words are in the
# samples of Stages 00a to 04. The biggest tables (PoliMorf, SGJP and
# the word lists of Stages 01 and 02, ten million rows each) still fit
# in ``MAX_SAMPLE_ROWS`` rows without thinning.
SAMPLE_MODULUS = 16384

# Relation types that read the same from either word. The pipeline
# stores such a relation once, in sorted word order, and the readers
# mark it with the direction ``symmetric``. ``see_also`` is also
# reported by the directed observatory reader, so readers that never
# emit it exclude that one type from their symmetric set.
SYMMETRIC_RELATIONS = frozenset(
    {"family", "synonym", "antonym", "variant", "see_also"}
)

# Labels of the UW Observatory field columns that name other words.
# The lexical reader maps them to relations (``UW_LINKS``) and the
# Stage 00c lift keeps the columns they label.
OBSERVATORIUM_SEE_ALSO_LABEL = "Odsyłacze"
OBSERVATORIUM_VARIANT_LABEL = "Warianty"

# Namespace of the XML attribute names and the identifier attribute in
# it, as ``ElementTree`` spells them in attribute keys.
XML_NS = "{http://www.w3.org/XML/1998/namespace}"
XML_ID = f"{XML_NS}id"

__all__ = [
    "EMPTY_CELL",
    "FULL_SAMPLE_LIMIT",
    "MAX_SAMPLE_BYTES",
    "MAX_SAMPLE_ROWS",
    "MIN_SAMPLE_ROWS",
    "MORFEUSZ_COLUMNS",
    "OBSERVATORIUM_SEE_ALSO_LABEL",
    "OBSERVATORIUM_VARIANT_LABEL",
    "SAMPLE_MODULUS",
    "SYMMETRIC_RELATIONS",
    "UNISEGMENTS_COLUMNS",
    "XML_ID",
    "XML_NS",
]
