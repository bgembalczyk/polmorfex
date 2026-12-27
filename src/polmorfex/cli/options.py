"""Option groups of the command line interface.

Every group is a frozen dataclass that ``cyclopts`` flattens into
``--option`` flags, so a command takes a few option objects instead of
one parameter per flag.
"""

from dataclasses import dataclass
from pathlib import Path  # noqa: TC003 - cyclopts reads it at run time
from typing import Annotated, Literal

from cyclopts import Parameter, validators

from polmorfex.core.paths import (
    DEFAULT_DOWNLOADS_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_STAGES_DIR,
)

type StageName = Literal[
    "00a",
    "00b",
    "00c",
    "00d",
    "00",
]
type Workers = Annotated[
    int | None,
    Parameter(
        validator=validators.Number(gte=1),
        help="Number of worker processes (defaults to all CPU cores).",
    ),
]


@Parameter(name="*")
@dataclass(frozen=True, kw_only=True)
class SourcesDirArgs:
    """Location of the committed sources."""

    sources_dir: Annotated[
        Path,
        Parameter(
            help=(
                "Directory with committed sources and SOURCE.yaml manifests."
            )
        ),
    ] = DEFAULT_SOURCES_DIR


@Parameter(name="*")
@dataclass(frozen=True, kw_only=True)
class DataDirArgs(SourcesDirArgs):
    """Locations of the committed and the downloaded sources."""

    downloads_dir: Annotated[
        Path,
        Parameter(help="Directory for externally downloaded source files."),
    ] = DEFAULT_DOWNLOADS_DIR


@Parameter(name="*")
@dataclass(frozen=True, kw_only=True)
class RunArgs(DataDirArgs):
    """Options of the whole-pipeline ``run`` command."""

    from_stage: StageName = "00"
    to_stage: StageName = "00d"
    stages_dir: Annotated[
        Path, Parameter(help="Root output directory for stage artifacts.")
    ] = DEFAULT_STAGES_DIR
    workers: Workers = None
