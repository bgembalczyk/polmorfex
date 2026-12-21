"""Stage specifications, output directories, and named dependencies."""

from dataclasses import dataclass
from graphlib import CycleError, TopologicalSorter

from polmorfex.core.paths import (
    BASE_LEMMAS_DIRNAME,
    COMPOUNDS_DIRNAME,
    DERIVATIONAL_SEG_DIRNAME,
    INFLECTIONAL_SEG_DIRNAME,
    MORPH_INVENTORY_DIRNAME,
    PARSED_SOURCES_DIRNAME,
    RAW_SOURCES_DIRNAME,
    SOURCE_WORDS_DIRNAME,
    WORD_RELATIONS_DIRNAME,
    WORDS_DIRNAME,
)
from polmorfex.pipeline.constants import STAGES

# STAGES is re-exported from polmorfex.pipeline.constants, where it is
# the single source of truth for stage names and their order.
__all__ = [
    "DEPENDENCIES",
    "STAGES",
    "STAGE_BY_NAME",
    "STAGE_DIRS",
    "STAGE_SPECS",
    "StageSpec",
    "validate_stage_specs",
]


@dataclass(frozen=True, slots=True)
class StageSpec:
    """Single declaration of a pipeline stage and its named inputs."""

    name: str
    dirname: str
    depends_on: tuple[str, ...] = ()


STAGE_SPECS: tuple[StageSpec, ...] = (
    StageSpec("00a", RAW_SOURCES_DIRNAME, ()),
    StageSpec("00b", SOURCE_WORDS_DIRNAME, ("00a",)),
    StageSpec("00c", PARSED_SOURCES_DIRNAME, ("00b",)),
    StageSpec("01", WORDS_DIRNAME, ("00c",)),
    StageSpec("02", WORD_RELATIONS_DIRNAME, ("00c", "01")),
    StageSpec("03a", BASE_LEMMAS_DIRNAME, ("01",)),
    StageSpec("03b", DERIVATIONAL_SEG_DIRNAME, ("02",)),
    StageSpec("03c", COMPOUNDS_DIRNAME, ("02", "03b")),
    StageSpec("03d", INFLECTIONAL_SEG_DIRNAME, ("02", "03b", "03c")),
    StageSpec(
        "04",
        MORPH_INVENTORY_DIRNAME,
        ("00c", "02", "03a", "03b", "03c", "03d"),
    ),
)

# The stage names declared by STAGE_SPECS must match the canonical
# STAGES tuple (names and order) from polmorfex.pipeline.constants.
_spec_names: tuple[str, ...] = tuple(spec.name for spec in STAGE_SPECS)
if _spec_names != STAGES:
    msg = (
        f"STAGE_SPECS names {_spec_names} differ from the canonical "
        f"STAGES order {STAGES}"
    )
    raise ValueError(msg)


def validate_stage_specs(specs: tuple[StageSpec, ...] = STAGE_SPECS) -> None:
    """Verify stage names are unique and dependencies form a DAG."""
    seen: dict[str, int] = {}
    graph: dict[str, tuple[str, ...]] = {}
    for index, spec in enumerate(specs):
        if spec.name in seen:
            msg = f"Duplicate stage name: {spec.name!r}"
            raise ValueError(msg)
        for dep in spec.depends_on:
            if dep not in seen:
                msg = (
                    f"Stage {spec.name!r} depends on unknown or later "
                    f"stage {dep!r}"
                )
                raise ValueError(msg)
        seen[spec.name] = index
        graph[spec.name] = spec.depends_on
    try:
        TopologicalSorter(graph).prepare()
    except CycleError as exc:
        msg = f"Cyclic stage dependencies: {exc}"
        raise ValueError(msg) from exc


validate_stage_specs()

STAGE_BY_NAME: dict[str, StageSpec] = {spec.name: spec for spec in STAGE_SPECS}
STAGE_DIRS: tuple[str, ...] = tuple(spec.dirname for spec in STAGE_SPECS)
_STAGE_INDEX: dict[str, int] = {
    spec.name: index for index, spec in enumerate(STAGE_SPECS)
}
DEPENDENCIES: tuple[tuple[int, ...], ...] = tuple(
    tuple(_STAGE_INDEX[dep] for dep in spec.depends_on) for spec in STAGE_SPECS
)
