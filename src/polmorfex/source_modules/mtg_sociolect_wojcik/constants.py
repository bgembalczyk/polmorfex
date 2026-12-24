"""Patterns of the MTG slang dictionary."""

import re

__all__ = ["MTG_ENTRY", "MTG_METADATA"]

# The first line of the dictionary: a headword and its definition.
MTG_ENTRY = re.compile(r"^\S+ (?:\(wym[^)]*\) )?\u2018", re.MULTILINE)
# Etymons ``<ang. ...>`` and pronunciations ``(wym. ...)``.
MTG_METADATA = re.compile(r"<[^<>]*>|\(wym\.[^()]*\)")
