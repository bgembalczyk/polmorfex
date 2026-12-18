"""Limits and patterns shared by the table writers."""

import re

FULL_SAMPLE_LIMIT = 1000
DEFAULT_SAMPLE_MODULUS = 100
# Source name of rows defined by this project rather than imported.
PROJECT_SOURCE = "polmorfex"
EMAIL = re.compile(r"[\w.+-]@[\w-]+\.\w")
COUNT_COLUMNS = ("morph", "words")
