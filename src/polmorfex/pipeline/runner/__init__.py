"""End-to-end execution of the polmorfex morphological pipeline."""

from polmorfex.pipeline.runner.constants import (
    DEPENDENCIES,
    STAGE_BY_NAME,
    STAGE_DIRS,
    STAGE_SPECS,
    STAGES,
    StageSpec,
    validate_stage_specs,
)
from polmorfex.pipeline.runner.dataclasses import (
    PipelineOptions,
    PipelineResult,
)
from polmorfex.pipeline.runner.functions import (
    execute,
    load_source_config,
    run_pipeline,
    stage_range,
)
from polmorfex.pipeline.runner.protocols import StageResult, StageTask
from polmorfex.pipeline.runner.stage_tasks import stage_tasks

__all__ = [
    "DEPENDENCIES",
    "STAGES",
    "STAGE_BY_NAME",
    "STAGE_DIRS",
    "STAGE_SPECS",
    "PipelineOptions",
    "PipelineResult",
    "StageResult",
    "StageSpec",
    "StageTask",
    "execute",
    "load_source_config",
    "run_pipeline",
    "stage_range",
    "stage_tasks",
    "validate_stage_specs",
]
