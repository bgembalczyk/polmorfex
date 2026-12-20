"""Constants shared by the texts readers."""

import re

# The first line of the dictionary: a headword and its definition.
MTG_ENTRY = re.compile(r"^\S+ (?:\(wym[^)]*\) )?\u2018", re.MULTILINE)
# Etymons ``<ang. ...>`` and pronunciations ``(wym. ...)``.
MTG_METADATA = re.compile(r"<[^<>]*>|\(wym\.[^()]*\)")
