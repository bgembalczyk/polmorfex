"""The ``SyncStatus`` enum."""

from enum import StrEnum


class SyncStatus(StrEnum):
    """What happened to one declared file."""

    OK = "ok"
    CACHED = "ok (cached)"
    DOWNLOADED = "downloaded"
    UPDATED = "updated"
    LOCAL_MISSING = "local copy missing"
    LOCAL_MISMATCH = "local copy mismatch"
