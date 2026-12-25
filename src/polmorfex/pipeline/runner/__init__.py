"""End-to-end execution of the polmorfex morphological pipeline."""

from polmorfex.pipeline.runner.constants import STAGES
from polmorfex.pipeline.runner.dataclasses import (
    PipelineOptions,
    StageDefinition,
)
from polmorfex.pipeline.runner.functions import (
    execute,
    run_pipeline,
    validate_stage_specs,
)
from polmorfex.pipeline.runner.protocols import StageResult, StageTask
from polmorfex.pipeline.runner.registry import (
    DEPENDENCIES,
    STAGE_BY_NAME,
    STAGE_DIRS,
    STAGE_SPECS,
)

__all__ = [
    "DEPENDENCIES",
    "STAGES",
    "STAGE_BY_NAME",
    "STAGE_DIRS",
    "STAGE_SPECS",
    "PipelineOptions",
    "StageDefinition",
    "StageResult",
    "StageTask",
    "execute",
    "run_pipeline",
    "validate_stage_specs",
]
