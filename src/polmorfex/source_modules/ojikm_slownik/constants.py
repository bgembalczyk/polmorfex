"""Constants of the ``ojikm_slownik`` source."""

import re

__all__ = ["EXAMPLES_HEADING_RE"]

EXAMPLES_HEADING_RE = re.compile(r"Przykłady?\s+użyci[ań]:?", re.IGNORECASE)
