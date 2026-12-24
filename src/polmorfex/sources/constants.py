"""Constants shared across the sources package."""

import re

SHA256_RE = re.compile(r"[0-9a-f]{64}")
# License texts, READMEs and PDF originals are kept next to the
# manifest for people; the data they describe is read from other files.
REFERENCE_STEMS = frozenset(
    {"license", "licence", "copying", "readme", "upstream-readme"}
)

__all__ = [
    "REFERENCE_STEMS",
    "SHA256_RE",
]
