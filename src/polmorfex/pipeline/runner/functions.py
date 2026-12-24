"""Loading, selection, and execution helpers for pipeline runs."""

import time
from graphlib import CycleError, TopologicalSorter
from typing import TYPE_CHECKING

from polmorfex.core.io import locked_roots
from polmorfex.core.source_flags import select_sources
from polmorfex.pipeline.runner.constants import STAGES
from polmorfex.pipeline.runner.dataclasses import (
    PipelineOptions,
    StageDefinition,
)
from polmorfex.pipeline.runner.registry import (
    STAGE_DIRS,
    STAGE_SPECS,
)
from polmorfex.pipeline.runner.stage_tasks import stage_tasks

if TYPE_CHECKING:
    from polmorfex.pipeline.runner.protocols import StageResult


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


def stage_range(opts: PipelineOptions) -> range:
    """Return the indexes of the stages selected by ``opts``."""
    return opts.stage_range()


def execute(
    opts: PipelineOptions,
    indices: range,
) -> tuple[dict[str, StageResult], float]:
    """Run the stages; return their results and the elapsed seconds."""
    t0 = time.perf_counter()
    tasks = stage_tasks(opts)
    results: dict[str, StageResult] = {}
    for index in indices:
        results[STAGES[index]] = tasks[index]()
    return results, round(time.perf_counter() - t0, 2)


def run_pipeline(
    options: PipelineOptions | None = None,
) -> tuple[dict[str, StageResult], float]:
    """Run the inclusive stage range under a pipeline directory lock."""
    validate_stage_specs()
    opts = options if options is not None else PipelineOptions()
    indices = stage_range(opts)
    # Refuse unknown and unsupported sources before touching any output.
    manifests = select_sources(opts.sources_dir, opts.source_ids)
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
