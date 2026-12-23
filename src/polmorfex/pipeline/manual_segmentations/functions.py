"""Functions of the ``manual_segmentations`` step of Stage 04."""

from collections import Counter, defaultdict
from contextlib import ExitStack
from itertools import repeat
from typing import TYPE_CHECKING, Any, cast

from polmorfex.core.io import SampledTsvWriter, load_yaml, sample_path_of
from polmorfex.core.morphology import MORPH_SEPARATOR
from polmorfex.core.paths import SUMMARY_FILENAME
from polmorfex.core.sampling import in_canary_sample
from polmorfex.core.source_flags import Capability, sources_with, spec_of
from polmorfex.pipeline.manual_segmentations.annotation import Annotation
from polmorfex.pipeline.manual_segmentations.constants import (
    DEFERRED,
    EVAL,
    EVAL_MODULUS,
    MANUAL_COLUMNS,
    MANUAL_SEGMENTATIONS_FILENAME,
    STATUSES,
    TRAIN,
)
from polmorfex.pipeline.manual_segmentations.named_tuples import AnnotationRow
from polmorfex.pipeline.parsed_parquet import (
    HINTS,
    decode_inflection,
    decode_nested,
)
from polmorfex.pipeline.parsed_sources import parsed_word_batch_inputs

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence
    from pathlib import Path

    import pyarrow as pa

    from polmorfex.core.types import Inflection
    from polmorfex.pipeline.types import Heuristic
    from polmorfex.readers import Entry
    from polmorfex.readers.base.entry import Analysis, Morph


def intervals(indexes: Iterable[int]) -> tuple[tuple[int, int], ...]:
    """Group sorted code point indexes into ``[start, end)`` runs."""
    runs: list[tuple[int, int]] = []
    for index in sorted(indexes):
        if runs and runs[-1][1] == index:
            runs[-1] = (runs[-1][0], index + 1)
        else:
            runs.append((index, index + 1))
    return tuple(runs)


def format_spans(spans: tuple[tuple[tuple[int, int], ...], ...]) -> str:
    """Render the intervals of each segment as ``0:5+5:6``."""
    return MORPH_SEPARATOR.join(
        ",".join(f"{start}:{end}" for start, end in segment)
        for segment in spans
    )


def partition(form: str, raw: object) -> list[dict[str, Any]] | None:
    """Return the segments of ``raw`` if they partition ``form``."""
    if not isinstance(raw, list) or not raw:
        return None
    flat: list[int] = []
    for item in raw:
        span = item.get("span") if isinstance(item, dict) else None
        if not isinstance(span, list) or not span:
            return None
        if not all(
            isinstance(i, int) and not isinstance(i, bool) for i in span
        ):
            return None
        flat.extend(span)
    if sorted(flat) != list(range(len(form))):
        return None
    return sorted(raw, key=lambda item: min(item["span"]))


def annotation_of(
    source: str, rows: Sequence[Entry | AnnotationRow]
) -> Annotation:
    """Turn the Stage 00c record rows into one annotation."""
    return Annotation.from_row(source, rows)


def boundary_tables(parsed_sources_dir: Path) -> dict[str, Path]:
    """Map the boundary sources of Stage 00c to their tables."""
    summary_path = parsed_sources_dir / SUMMARY_FILENAME
    if not summary_path.is_file():
        msg = f"Stage 00c summary is missing: {summary_path}"
        raise ValueError(msg)
    summary = cast(
        "dict[str, Any]",
        load_yaml(summary_path.read_text(encoding="utf-8")),
    )
    tables = summary["tables"]
    return {
        source: parsed_sources_dir / tables[source]["path"]
        for source in sorted(
            sources_with(Capability.BOUNDARIES) & tables.keys()
        )
    }


def batch_annotation_rows(
    batch: pa.RecordBatch,
) -> Iterator[AnnotationRow]:
    """Yield annotation rows directly from an Arrow ``RecordBatch``."""
    names = set(batch.schema.names)
    n = batch.num_rows
    forms = cast("list[str]", batch["form"].to_pylist())
    segmentations: Iterable[str] = (
        cast("list[str]", batch["segmentation"].to_pylist())
        if "segmentation" in names
        else repeat("", n)
    )
    inflections: Iterable[Inflection | None] = (
        decode_inflection(cast("pa.StructArray", batch["inflection"]))
        if "inflection" in names
        else repeat(None, n)
    )
    analyses: Iterable[tuple[Analysis, ...]] = (
        cast(
            "Iterable[tuple[Analysis, ...]]",
            decode_nested(HINTS["analyses"], batch["analyses"]),
        )
        if "analyses" in names
        else repeat((), n)
    )
    morphs: Iterable[tuple[Morph, ...]] = (
        cast(
            "Iterable[tuple[Morph, ...]]",
            decode_nested(HINTS["morphs"], batch["morphs"]),
        )
        if "morphs" in names
        else repeat((), n)
    )
    for row in zip(
        forms, segmentations, inflections, analyses, morphs, strict=True
    ):
        yield AnnotationRow(*row)


def read_annotations(parsed_sources_dir: Path) -> list[Annotation]:
    """Read the manual annotations of the boundary sources."""
    annotations: list[Annotation] = []
    inputs = parsed_word_batch_inputs(
        parsed_sources_dir,
        1,
        columns=(
            "form",
            "segmentation",
            "inflection",
            "analyses",
            "morphs",
        ),
        source_ids=set(boundary_tables(parsed_sources_dir)),
    )
    for source, reader in inputs:
        record: list[AnnotationRow] = []
        for batch in reader():
            for row in batch_annotation_rows(batch):
                # The first row of a record is the one with the lemmas.
                if row.inflection is not None and record:
                    annotations.append(Annotation.from_row(source, record))
                    record = []
                record.append(row)
        if record:
            annotations.append(Annotation.from_row(source, record))
    return annotations


def find(parent: dict[str, str], item: str) -> str:
    """Return the root of ``item``, compressing the path."""
    parent.setdefault(item, item)
    while parent[item] != item:
        parent[item] = parent[parent[item]]
        item = parent[item]
    return item


def lemma_families(groups: Iterable[tuple[str, ...]]) -> dict[str, str]:
    """Map each lemma to the smallest lemma of its family.

    Lemmas listed together for one form belong to one family, and so do
    the families that share a lemma.
    """
    parent: dict[str, str] = {}
    for group in groups:
        for lemma in group:
            first, other = find(parent, group[0]), find(parent, lemma)
            parent[max(first, other)] = min(first, other)
    return {lemma: find(parent, lemma) for lemma in list(parent)}


def split_of(family: str) -> str:
    """Return ``eval`` for a held-out family, else ``train``."""
    return EVAL if in_canary_sample(family, EVAL_MODULUS) else TRAIN


def write_manual_segmentations(
    out_dir: Path,
    annotations: list[Annotation],
    heuristic: Heuristic,
    public_sources: int,
) -> tuple[dict[str, object], dict[str, object]]:
    """Write the manual table; return its summary and the coverage."""
    families = lemma_families(item.family_keys() for item in annotations)
    splits = {lemma: split_of(family) for lemma, family in families.items()}
    group: defaultdict[tuple[str, str], list[Annotation]] = defaultdict(list)
    for item in annotations:
        group[item.source, item.word.lower()].append(item)
    per_source: dict[str, Counter[str]] = defaultdict(Counter)
    evaluation: Counter[str] = Counter()
    stack = ExitStack()
    path = out_dir / MANUAL_SEGMENTATIONS_FILENAME
    table_writer = SampledTsvWriter(
        stack,
        (path, sample_path_of(path)),
        MANUAL_COLUMNS,
        public_sources=public_sources,
    )
    for item in sorted(annotations, key=lambda a: (a.source, a.word)):
        split = splits[item.family_keys()[0]]
        others = sorted(
            {
                MORPH_SEPARATOR.join(other.segments)
                for other in group[item.source, item.word.lower()]
                if other is not item
                and not other.reason
                and other.segments != item.segments
            }
        )
        known = heuristic.get(item.word.lower(), [])
        text, status = item.as_row(
            split, others, [(m, o) for m, o, _ in known]
        )
        # A cut resting on a closed source stays out of the sample.
        shown, _ = item.as_row(
            split, others, [(m, o) for m, o, public in known if public]
        )
        flag = spec_of(item.source).flag
        table_writer.write(
            tuple(text.split("\t")),
            sampled=True,
            sources=int(flag) if flag is not None else 0,
            sample_values=tuple(shown.split("\t")),
        )
        counts = per_source[item.source]
        counts["annotations"] += 1
        counts[f"status:{status}"] += 1
        counts[f"split:{split}"] += 1
        if item.reason:
            counts[f"reason:{item.reason}"] += 1
        if split == EVAL:
            evaluation[status] += 1
    stack.close()
    table = table_writer.summary(out_dir)
    seen: defaultdict[str, set[str]] = defaultdict(set)
    for item in annotations:
        for lemma in item.family_keys():
            seen[lemma].add(splits[lemma])
    both = [lemma for lemma, found in seen.items() if len(found) > 1]
    return table, {
        "requested": True,
        "sources": {
            source: coverage_of(counts)
            for source, counts in sorted(per_source.items())
        },
        "evaluation": {
            "split": EVAL,
            "annotations": sum(evaluation.values()),
            **{status: evaluation[status] for status in STATUSES},
        },
        "leakage": {
            "eval_modulus": EVAL_MODULUS,
            "families": len(set(families.values())),
            "lemmas_in_both_splits": len(both),
        },
    }


def pick(counts: Counter[str], prefix: str) -> dict[str, int]:
    """Return the counts starting with ``prefix``, names stripped."""
    return {
        key.removeprefix(prefix): value
        for key, value in sorted(counts.items())
        if key.startswith(prefix)
    }


def coverage_of(counts: Counter[str]) -> dict[str, object]:
    """Group the counters of one source by what they count."""
    return {
        "annotations": counts["annotations"],
        "carried": counts["annotations"] - counts[f"status:{DEFERRED}"],
        "status": pick(counts, "status:"),
        "deferred_reasons": pick(counts, "reason:"),
        "split": pick(counts, "split:"),
    }
