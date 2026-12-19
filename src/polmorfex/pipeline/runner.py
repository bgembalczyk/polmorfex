"""End-to-end execution of the polmorfex morphological pipeline."""

import time
from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING, cast

import yaml

from polmorfex.core.io import locked_roots, stage_finalizer
from polmorfex.core.paths import (
    BASE_LEMMAS_DIRNAME,
    COMPOUNDS_DIRNAME,
    DEFAULT_DOWNLOADS_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_STAGES_DIR,
    DERIVATIONAL_SEG_DIRNAME,
    INFLECTIONAL_SEG_DIRNAME,
    MORPH_INVENTORY_DIRNAME,
    PARSED_SOURCES_DIRNAME,
    RAW_SOURCES_DIRNAME,
    SOURCE_WORDS_DIRNAME,
    WORD_RELATIONS_DIRNAME,
    WORDS_DIRNAME,
)
from polmorfex.core.source_flags import select_sources
from polmorfex.pipeline.base_lemmas import (
    BaseLemmasOptions,
    BaseLemmasResult,
    collect_base_lemmas,
)
from polmorfex.pipeline.compound_detection import (
    CompoundDetectionOptions,
    CompoundDetectionResult,
    detect_compounds,
)
from polmorfex.pipeline.derivational_segmentation import (
    DerivationalSegmentationOptions,
    DerivationalSegmentationResult,
    segment_derivations,
)
from polmorfex.pipeline.inflectional_segmentation import (
    InflectionalSegmentationOptions,
    InflectionalSegmentationResult,
    segment_inflections,
)
from polmorfex.pipeline.morph_inventory import (
    MorphInventoryOptions,
    MorphInventoryResult,
    build_morph_inventory,
)
from polmorfex.pipeline.parsed_sources import (
    ParsedSourcesOptions,
    ParsedSourcesResult,
    parse_sources,
)
from polmorfex.pipeline.raw_sources import (
    RawSourcesOptions,
    export_raw_sources,
)
from polmorfex.pipeline.run_manifest import (
    RunLedger,
    StageSpec,
    code_fingerprint,
    manifest_fingerprints,
    runtime_fingerprint,
    source_fingerprints,
    stage_parameters,
)
from polmorfex.pipeline.source_words import (
    SourceWordsOptions,
    export_source_words,
)
from polmorfex.pipeline.word_relations import (
    WordRelationsOptions,
    WordRelationsResult,
    build_word_relations,
)
from polmorfex.pipeline.words import (
    WordsOptions,
    WordsResult,
    collect_words,
)

if TYPE_CHECKING:
    from pathlib import Path
    from typing import Protocol

    from _typeshed import DataclassInstance

    from polmorfex.sources import SourceManifest

    class StageResult(Protocol):
        """Shared summary metadata for a completed stage."""

        @property
        def elapsed_seconds(self) -> float:
            """Time spent executing the stage."""
            ...

        @property
        def summary_path(self) -> Path:
            """Location of the stage summary."""
            ...

    class StageTask(Protocol):
        """A stage bound to its immutable options."""

        @property
        def args(self) -> tuple[DataclassInstance, ...]:
            """Return the bound arguments."""
            ...

        def __call__(self) -> StageResult:
            """Execute a stage."""
            ...


STAGES = ("00a", "00b", "00c", "01", "02", "03a", "03b", "03c", "03d", "04")
STAGE_DIRS = (
    RAW_SOURCES_DIRNAME,
    SOURCE_WORDS_DIRNAME,
    PARSED_SOURCES_DIRNAME,
    WORDS_DIRNAME,
    WORD_RELATIONS_DIRNAME,
    BASE_LEMMAS_DIRNAME,
    DERIVATIONAL_SEG_DIRNAME,
    COMPOUNDS_DIRNAME,
    INFLECTIONAL_SEG_DIRNAME,
    MORPH_INVENTORY_DIRNAME,
)
DEPENDENCIES = (
    (),
    (0,),
    (1,),
    (2,),
    (2, 3),
    (3,),
    (4,),
    (4, 6),
    (4, 6, 7),
    (1, 4, 5, 6, 7, 8),
)


def load_source_config(path: Path) -> frozenset[str]:
    """Load a nonempty allowlist of source IDs from YAML."""
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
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


@dataclass(frozen=True, slots=True)
class PipelineOptions:
    """Top-level paths and concurrency for a full pipeline run."""

    sources_dir: Path = DEFAULT_SOURCES_DIR
    downloads_dir: Path = DEFAULT_DOWNLOADS_DIR
    stages_dir: Path = DEFAULT_STAGES_DIR
    workers: int | None = None
    from_stage: str = "00"
    to_stage: str = "04"
    source_ids: frozenset[str] | None = None


@dataclass(frozen=True, slots=True)
class PipelineResult:
    """Completed stages with named access to stage results."""

    stages: dict[str, StageResult]
    elapsed_seconds: float

    @property
    def parsed_sources(self) -> ParsedSourcesResult:
        """Return the result of Stage 00c."""
        return cast("ParsedSourcesResult", self.stages["00c"])

    @property
    def words(self) -> WordsResult:
        """Return the result of Stage 01."""
        return cast("WordsResult", self.stages["01"])

    @property
    def word_relations(self) -> WordRelationsResult:
        """Return the result of Stage 02."""
        return cast("WordRelationsResult", self.stages["02"])

    @property
    def base_lemmas(self) -> BaseLemmasResult:
        """Return the result of Stage 03a."""
        return cast("BaseLemmasResult", self.stages["03a"])

    @property
    def derivations(self) -> DerivationalSegmentationResult:
        """Return the result of Stage 03b."""
        return cast("DerivationalSegmentationResult", self.stages["03b"])

    @property
    def compounds(self) -> CompoundDetectionResult:
        """Return the result of Stage 03c."""
        return cast("CompoundDetectionResult", self.stages["03c"])

    @property
    def inflections(self) -> InflectionalSegmentationResult:
        """Return the result of Stage 03d."""
        return cast("InflectionalSegmentationResult", self.stages["03d"])

    @property
    def morph_inventory(self) -> MorphInventoryResult:
        """Return the result of Stage 04."""
        return cast("MorphInventoryResult", self.stages["04"])


def stage_tasks(
    opts: PipelineOptions,
) -> tuple[StageTask, ...]:
    """Bind individual stage functions to the shared paths."""
    stages = opts.stages_dir

    parsed_dir = stages / PARSED_SOURCES_DIRNAME
    words_dir = stages / WORDS_DIRNAME
    base_dir = stages / BASE_LEMMAS_DIRNAME
    relations_dir = stages / WORD_RELATIONS_DIRNAME
    deriv_seg_dir = stages / DERIVATIONAL_SEG_DIRNAME
    compounds_dir = stages / COMPOUNDS_DIRNAME
    infl_seg_dir = stages / INFLECTIONAL_SEG_DIRNAME
    inventory_dir = stages / MORPH_INVENTORY_DIRNAME

    return (
        partial(
            export_raw_sources,
            RawSourcesOptions(
                sources_dir=opts.sources_dir,
                downloads_dir=opts.downloads_dir,
                output_dir=stages / RAW_SOURCES_DIRNAME,
                workers=opts.workers,
                source_ids=opts.source_ids,
            ),
        ),
        partial(
            export_source_words,
            SourceWordsOptions(
                sources_dir=opts.sources_dir,
                raw_dir=stages / RAW_SOURCES_DIRNAME,
                output_dir=stages / SOURCE_WORDS_DIRNAME,
                workers=opts.workers,
            ),
        ),
        partial(
            parse_sources,
            ParsedSourcesOptions(
                sources_dir=opts.sources_dir,
                source_words_dir=stages / SOURCE_WORDS_DIRNAME,
                output_dir=parsed_dir,
                workers=opts.workers,
                source_ids=opts.source_ids,
            ),
        ),
        partial(
            collect_words,
            WordsOptions(
                sources_dir=opts.sources_dir,
                downloads_dir=opts.downloads_dir,
                output_dir=words_dir,
                workers=opts.workers,
                parsed_sources_dir=parsed_dir,
            ),
        ),
        partial(
            build_word_relations,
            WordRelationsOptions(
                words_dir=words_dir,
                sources_dir=opts.sources_dir,
                downloads_dir=opts.downloads_dir,
                output_dir=relations_dir,
                workers=opts.workers,
                parsed_sources_dir=parsed_dir,
            ),
        ),
        partial(
            collect_base_lemmas,
            BaseLemmasOptions(
                words_dir=words_dir,
                sources_dir=opts.sources_dir,
                output_dir=base_dir,
            ),
        ),
        partial(
            segment_derivations,
            DerivationalSegmentationOptions(
                sources_dir=opts.sources_dir,
                word_relations_dir=relations_dir,
                output_dir=deriv_seg_dir,
            ),
        ),
        partial(
            detect_compounds,
            CompoundDetectionOptions(
                sources_dir=opts.sources_dir,
                derivations_seg_dir=deriv_seg_dir,
                word_relations_dir=relations_dir,
                output_dir=compounds_dir,
            ),
        ),
        partial(
            segment_inflections,
            InflectionalSegmentationOptions(
                sources_dir=opts.sources_dir,
                word_relations_dir=relations_dir,
                derivations_seg_dir=deriv_seg_dir,
                compounds_dir=compounds_dir,
                output_dir=infl_seg_dir,
            ),
        ),
        partial(
            build_morph_inventory,
            MorphInventoryOptions(
                sources_dir=opts.sources_dir,
                base_lemmas_dir=base_dir,
                word_relations_dir=relations_dir,
                derivations_seg_dir=deriv_seg_dir,
                compounds_dir=compounds_dir,
                inflections_seg_dir=infl_seg_dir,
                source_words_dir=stages / SOURCE_WORDS_DIRNAME,
                output_dir=inventory_dir,
            ),
        ),
    )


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
