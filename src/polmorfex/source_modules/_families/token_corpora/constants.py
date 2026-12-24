"""Patterns of the token corpora."""

import re

__all__ = ["NOT_TEXT", "TOKEN", "WORD"]

# Stage 00b keeps links, mentions, censored words and punctuation.
TOKEN = re.compile(
    r"https?://\S+|www\.\S+|@\w+|\S*\w\*\w\S*|\w+(?:[-'\u2019]\w+)*|[^\w\s]+"
)
# Links, mentions and censored words are not running text.
NOT_TEXT = re.compile(r"https?://\S+|www\.\S+|@\w+|\S*\w\*\w\S*")
WORD = re.compile(r"\w+(?:[-'\u2019]\w+)*")
