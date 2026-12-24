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

__all__ = ["UNISEGMENTS_COLUMNS"]
