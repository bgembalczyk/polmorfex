"""Loading, selection, and execution helpers for pipeline runs."""

import time
from functools import partial
from graphlib import CycleError, TopologicalSorter
from typing import TYPE_CHECKING, cast

import yaml

from polmorfex.core.io import load_yaml, locked_roots, stage_finalizer
from polmorfex.core.source_flags import select_sources
from polmorfex.pipeline.run_manifest import (
    RunLedger,
    StageSpec,
    manifest_fingerprints,
    runtime_fingerprint,
    source_fingerprints,
)
from polmorfex.pipeline.runner.constants import STAGES
from polmorfex.pipeline.runner.dataclasses import (
    PipelineOptions,
    StageDefinition,
)
from polmorfex.pipeline.runner.pipeline_result import PipelineResult
from polmorfex.pipeline.runner.registry import (
    DEPENDENCIES,
    STAGE_DIRS,
    STAGE_SPECS,
)
from polmorfex.pipeline.runner.stage_tasks import stage_tasks

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.pipeline.runner.protocols import StageResult
    from polmorfex.sources import SourceManifest


def load_source_config(path: Path) -> frozenset[str]:
    """Load a nonempty allowlist of source IDs from YAML."""
    try:
        data = load_yaml(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        msg = f"Invalid YAML in {path}: {exc}"
        raise ValueError(msg) from exc
    if not isinstance(data, dict) or set(data) != {"sources"}:
        msg = "Expected a YAML mapping with a sources list"
        raise ValueError(msg)
    sources = data["sources"]
    if (
        not isinstance(sources, list)
        or not sources
        or not all(isinstance(source, str) and source for source in sources)
    ):
        msg = "sources must be a nonempty list of source IDs"
        raise ValueError(msg)
    return frozenset(cast("list[str]", sources))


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
    manifests: list[SourceManifest],
) -> PipelineResult:
    """Run the selected stages and return the pipeline result."""
    t0 = time.perf_counter()
    tasks = stage_tasks(opts)
    specs = tuple(
        StageSpec.from_options(
            stage, opts.stages_dir / directory, task.args[0]
        )
        for stage, directory, task in zip(
            STAGES, STAGE_DIRS, tasks, strict=True
        )
    )
    ledger = RunLedger(
        specs,
        DEPENDENCIES,
        manifest_fingerprints(manifests),
        source_fingerprints(manifests, opts.downloads_dir),
        runtime_fingerprint(),
        tuple(manifests),
        opts.downloads_dir,
    )
    results: dict[str, StageResult] = {}
    for index in indices:
        ledger.check_dependencies(index)
        with stage_finalizer(partial(ledger.finalize, index)):
            result = tasks[index]()
        ledger.published(index)
        results[STAGES[index]] = result
    return PipelineResult(results, round(time.perf_counter() - t0, 2))


def run_pipeline(options: PipelineOptions | None = None) -> PipelineResult:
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
        return execute(opts, indices, manifests)
