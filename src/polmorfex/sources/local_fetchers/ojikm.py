"""Patterns shared by the OJiKM fetchers."""

import re

MULTI_SPACE_RE = re.compile(r"[ \t\xa0]+")


EXAMPLES_HEADING_RE = re.compile(r"Przykłady?\s+użyci[ań]:?", re.IGNORECASE)
