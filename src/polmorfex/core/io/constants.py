"""Names and patterns shared by the table writers."""

import re

# Source name of rows defined by this project rather than imported.
PROJECT_SOURCE = "polmorfex"
EMAIL = re.compile(r"[\w.+-]@[\w-]+\.\w")
# Characters that a tab-separated cell cannot hold raw.
ESCAPE = re.compile(r'[\x00-\x1f"\\]')
# Prefix of the public sample file kept beside a full table.
SAMPLE_PREFIX = "sample_"

# Constants for atomic publication of stage directories.
AT_FDCWD = -100
RENAME_EXCHANGE = 2
RENAME_SWAP = 2

__all__ = [
    "AT_FDCWD",
    "EMAIL",
    "ESCAPE",
    "PROJECT_SOURCE",
    "RENAME_EXCHANGE",
    "RENAME_SWAP",
    "SAMPLE_PREFIX",
]
