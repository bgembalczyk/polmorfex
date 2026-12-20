"""Constants shared across the sources package."""

import re

CHUNK_SIZE = 1024 * 1024
TIMEOUT_SECONDS = 60
ALLOWED_SCHEMES = frozenset({"http", "https"})
SHA256_RE = re.compile(r"[0-9a-f]{64}")
USER_AGENT = "polmorfex (https://github.com/bgembalczyk/polmorfex)"
