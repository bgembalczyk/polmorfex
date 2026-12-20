"""Constants shared across the sources package."""

import re

CHUNK_SIZE = 1024 * 1024
TIMEOUT_SECONDS = 60
ALLOWED_SCHEMES = frozenset({"http", "https"})
SHA256_RE = re.compile(r"[0-9a-f]{64}")
# Licence texts, READMEs and PDF originals are kept next to the
# manifest for people; the data they describe is read from other files.
REFERENCE_STEMS = frozenset(
    {"license", "licence", "copying", "readme", "upstream-readme"}
)
USER_AGENT = "polmorfex (https://github.com/bgembalczyk/polmorfex)"
