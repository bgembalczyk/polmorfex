"""Names and patterns shared by the table writers."""

import re

# Source name of rows defined by this project rather than imported.
PROJECT_SOURCE = "polmorfex"
EMAIL = re.compile(r"[\w.+-]@[\w-]+\.\w")
COUNT_COLUMNS = ("morph", "words")
