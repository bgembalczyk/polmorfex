"""Loading, selection, and execution helpers for pipeline runs."""

import time
from functools import partial
from typing import TYPE_CHECKING

import yaml

from polmorfex.core.io import load_yaml, locked_roots, stage_finalizer
from polmorfex.core.source_flags import select_sources
from polmorfex.pipeline.run_manifest import (
    RunLedger,
    StageSpec,
    code_fingerprint,
    manifest_fingerprints,
    runtime_fingerprint,
    source_fingerprints,
    stage_parameters,
)
from polmorfex.pipeline.runner.constants import (
    DEPENDENCIES,
    STAGE_DIRS,
    STAGES,
)
from polmorfex.pipeline.runner.dataclasses import (
    PipelineOptions,
    PipelineResult,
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
    return frozenset(sources)


def stage_range(opts: PipelineOptions) -> range:
    """Return the indexes of the stages selected by ``opts``."""
    start = {"00": "00a", "03": "03a"}.get(opts.from_stage, opts.from_stage)
    end = {"00": "00c", "03": "03d"}.get(opts.to_stage, opts.to_stage)
    if start not in STAGES or end not in STAGES:
        msg = f"Unknown stage range: {start}..{end}"
        raise ValueError(msg)
    first, last = STAGES.index(start), STAGES.index(end)
    if first > last:
        msg = f"Reversed stage range: {start}..{end}"
        raise ValueError(msg)
    return range(first, last + 1)


def execute(
    opts: PipelineOptions,
    indices: range,
    manifests: list[SourceManifest],
) -> PipelineResult:
    """Run the selected stages and return the pipeline result."""
    t0 = time.perf_counter()
    tasks = stage_tasks(opts)
    specs = tuple(
        StageSpec(
            stage,
            opts.stages_dir / directory,
            stage_parameters(task.args[0]),
            getattr(task.args[0], "workers", None),
            code_fingerprint(stage),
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
