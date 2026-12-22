"""Stage registry: DAG definitions, lookups, and dependency indexes."""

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
from polmorfex.pipeline.runner.dataclasses import StageDefinition

__all__ = [
    "DEPENDENCIES",
    "STAGES",
    "STAGE_BY_NAME",
    "STAGE_DIRS",
    "STAGE_SPECS",
]

STAGE_SPECS: tuple[StageDefinition, ...] = (
    StageDefinition("00a", RAW_SOURCES_DIRNAME, ()),
    StageDefinition("00b", SOURCE_WORDS_DIRNAME, ("00a",)),
    StageDefinition("00c", PARSED_SOURCES_DIRNAME, ("00b",)),
    StageDefinition("01", WORDS_DIRNAME, ("00c",)),
    StageDefinition("02", WORD_RELATIONS_DIRNAME, ("00c", "01")),
    StageDefinition("03a", BASE_LEMMAS_DIRNAME, ("01",)),
    StageDefinition("03b", DERIVATIONAL_SEG_DIRNAME, ("02",)),
    StageDefinition("03c", COMPOUNDS_DIRNAME, ("02", "03b")),
    StageDefinition("03d", INFLECTIONAL_SEG_DIRNAME, ("02", "03b", "03c")),
    StageDefinition(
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

STAGE_BY_NAME: dict[str, StageDefinition] = {
    spec.name: spec for spec in STAGE_SPECS
}
STAGE_DIRS: tuple[str, ...] = tuple(spec.dirname for spec in STAGE_SPECS)
DEPENDENCIES: tuple[tuple[int, ...], ...] = tuple(
    tuple(STAGES.index(dep) for dep in spec.depends_on) for spec in STAGE_SPECS
)
