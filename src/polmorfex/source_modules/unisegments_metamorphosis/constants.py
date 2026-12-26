"""Constants of the ``unisegments_metamorphosis`` source module."""

# Native table schema of the raw UniSegments Metamorphosis table. It
# includes ``annotation_json`` so one tuple describes the whole row.
UNISEGMENTS_COLUMNS = (
    "form",
    "lemma",
    "upos",
    "segmentation",
    "annotation_json",
)

# Coarse part of speech (Polish WFN) of each UniSegments UPOS tag.
UPOS = {
    "NOUN": "N",
    "PROPN": "N",
    "ADJ": "J",
    "ADV": "R",
    "VERB": "V",
    "AUX": "V",
}

__all__ = ["UNISEGMENTS_COLUMNS", "UPOS"]
