"""Regular expressions and shared constants of Stage 00b."""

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
SAMPLE_MODULUS = 300
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
