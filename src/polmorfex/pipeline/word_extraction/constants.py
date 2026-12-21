"""Constants of the ``word_extraction`` stage."""

import re

TOKEN = re.compile(
    r"https?://\S+|www\.\S+|@\w+|\S*\w\*\w\S*|\w+(?:[-'\u2019]\w+)*|[^\w\s]+"
)
BASE_COLUMNS = (
    "word",
    "source_file",
    "source_table",
    "source_row",
    "source_field",
)
KORBA_MORPHOLOGY = "ann_morphosyntax"
KORBA_SEGMENTATION = "ann_segmentation"
