"""Constants of the ``word_extraction`` stage."""

import re

ESCAPE = re.compile(r'[\x00-\x1f"\\]')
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
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
KORBA_MORPHOLOGY = "ann_morphosyntax"
KORBA_SEGMENTATION = "ann_segmentation"
