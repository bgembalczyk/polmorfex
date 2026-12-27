"""Loading, selection, and execution helpers for pipeline runs."""

import time
from graphlib import CycleError, TopologicalSorter

from polmorfex.core.io import locked_roots
from polmorfex.pipeline.constants import STAGES
from polmorfex.pipeline.runner.dataclasses import (
    PipelineOptions,
    StageDefinition,
)
from polmorfex.pipeline.runner.protocols import StageResult
from polmorfex.pipeline.runner.registry import (
    STAGE_DIRS,
    STAGE_SPECS,
)
from polmorfex.sources import SourceManifest

# Pair returned by execute() and run_pipeline(): stage results keyed
# by stage name, plus the elapsed run time in seconds.
type PipelineRun = tuple[dict[str, StageResult], float]


def validate_stage_specs(
    specs: tuple[StageDefinition, ...] = STAGE_SPECS,
) -> None:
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


def execute(
    opts: PipelineOptions,
    indices: range,
) -> PipelineRun:
    """Run the stages; return their results and the elapsed seconds."""
    t0 = time.perf_counter()
    tasks = opts.stage_tasks()
    results: dict[str, StageResult] = {}
    for index in indices:
        results[STAGES[index]] = tasks[index]()
    return results, round(time.perf_counter() - t0, 2)


def run_pipeline(
    options: PipelineOptions | None = None,
) -> PipelineRun:
    """Run the inclusive stage range under a pipeline directory lock."""
    validate_stage_specs()
    opts = options if options is not None else PipelineOptions()
    indices = opts.stage_range()
    # Refuse unknown and unsupported sources before touching any output.
    manifests = SourceManifest.select(opts.sources_dir, opts.source_ids)
    if not manifests:
        msg = "No sources selected"
        raise ValueError(msg)
    opts.stages_dir.mkdir(parents=True, exist_ok=True)
    roots = {opts.stages_dir}
    roots.update(
        (opts.stages_dir / name).resolve().parent for name in STAGE_DIRS
    )
    with locked_roots(roots):
        return execute(opts, indices)
