"""``msgspec`` schema of ``SOURCE.yaml`` (shape and field rules)."""

from typing import Annotated, Literal

import msgspec

from polmorfex.sources.constants import SHA256_RE

type StorageMode = Literal["git", "external", "local"]
type NonEmptyStr = Annotated[str, msgspec.Meta(pattern=r"\S")]


class StatsSchema(msgspec.Struct, frozen=True):
    """The ``stats`` block of a file entry (only ``rows`` is used)."""

    rows: int | None = None


class FileSchema(msgspec.Struct, frozen=True, kw_only=True):
    """One entry of the ``files`` list."""

    path: NonEmptyStr
    storage: StorageMode = "git"
    sha256: NonEmptyStr | None = None
    sha1sums_url: NonEmptyStr | None = None
    url: NonEmptyStr | None = None
    expected_bytes: int | None = msgspec.field(default=None, name="bytes")
    split: str = ""
    columns: tuple[str, ...] = ()
    stats: StatsSchema | None = None

    def __post_init__(self) -> None:
        """Check the rules that span several fields."""
        if self.sha1sums_url is not None:
            if self.storage != "external" or self.sha256 is not None:
                msg = (
                    f"'sha1sums_url' for '{self.path}' requires "
                    "external storage and no 'sha256'"
                )
                raise ValueError(msg)
        elif self.sha256 is None:
            msg = f"Missing or invalid string field 'sha256' for '{self.path}'"
            raise ValueError(msg)
        elif not SHA256_RE.fullmatch(self.sha256.lower()):
            msg = f"Invalid 'sha256' for '{self.path}'"
            raise ValueError(msg)
        if self.storage == "external" and self.url is None:
            msg = f"External file '{self.path}' requires a 'url'"
            raise ValueError(msg)


class LicenseSchema(msgspec.Struct, frozen=True):
    """The ``license`` block (only the SPDX identifier is used)."""

    spdx: str | None = None


class ManifestSchema(msgspec.Struct, frozen=True, kw_only=True):
    """Top level of a ``SOURCE.yaml`` manifest."""

    source_id: NonEmptyStr = msgspec.field(name="id")
    name: NonEmptyStr
    files: Annotated[list[FileSchema], msgspec.Meta(min_length=1)]
    license: LicenseSchema | None = None
