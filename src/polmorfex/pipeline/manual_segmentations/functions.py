"""Functions of the ``manual_segmentations`` step of Stage 04."""

from collections import Counter, defaultdict
from contextlib import ExitStack
from functools import partial
from itertools import repeat
from typing import TYPE_CHECKING, Any, NamedTuple, cast

from polmorfex.core.constants import EMPTY_CELL
from polmorfex.core.io import SampledTsvWriter, load_yaml, sample_path_of
from polmorfex.core.morphology import MORPH_SEPARATOR
from polmorfex.core.paths import SUMMARY_FILENAME
from polmorfex.core.sampling import in_canary_sample
from polmorfex.core.source_flags import Capability, sources_with, spec_of
from polmorfex.pipeline.manual_segmentations.annotation import Annotation
from polmorfex.pipeline.manual_segmentations.constants import (
    AGREES,
    ALTERNATIVE_SEPARATOR,
    DEFERRED,
    DIFFERS,
    EVAL,
    EVAL_MODULUS,
    HEURISTIC_DIFFERS,
    LEMMA_SEPARATOR,
    MANUAL_COLUMNS,
    MANUAL_SEGMENTATIONS_FILENAME,
    NO_HEURISTIC,
    NO_SPANS,
    NOT_A_PARTITION,
    NOT_IN_STAGE_04,
    STATUSES,
    TEXT_DIFFERS,
    TRAIN,
)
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

    from polmorfex.pipeline.types import Heuristic
    from polmorfex.readers import Entry
    from polmorfex.readers.base.entry import Analysis, Morph


class _AnnotationRow(NamedTuple):
    """Lightweight projection of the fields ``annotation_of`` reads."""

    form: str
    segmentation: str
    inflection: tuple[tuple[str, ...], int, str] | None
    analyses: tuple[Analysis, ...]
    morphs: tuple[Morph, ...]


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
    source: str, rows: Sequence[Entry | _AnnotationRow]
) -> Annotation:
    """Turn the rows of a manual record of Stage 00c into an annotation.

    A form has a row for each of its lemmas; the first one has the
    lemmas of the form together, and every one has the part of speech
    and the grammatical features of its own lemma.
    """
    first = rows[0]
    word = first.form
    lemmas = tuple(
        part.lower()
        for part in (first.inflection[0] if first.inflection else ())
        if part
    )
    analyses = [row.analyses[0] for row in rows if row.analyses]
    features = "||".join(
        "|".join(f"{f.name}={f.value}" for f in a.features) for a in analyses
    )
    if not features.strip("|"):
        features = ""
    make = partial(
        Annotation,
        source,
        word,
        lemmas,
        "|".join(a.pos for a in analyses) or EMPTY_CELL,
        spec_of(source).annotation,
        EMPTY_CELL,
        EMPTY_CELL,
        features=features,
    )
    raw = [{"span": list(morph.span)} for morph in first.morphs]
    if not raw:
        return make(reason=NO_SPANS)
    segments = partition(word, raw)
    if segments is None:
        return make(reason=NOT_A_PARTITION)
    morphs = tuple(
        "".join(word[i] for i in sorted(item["span"])) for item in segments
    )
    written = tuple(part.strip() for part in first.segmentation.split("+"))
    if [m.casefold() for m in morphs] != [w.casefold() for w in written]:
        return make(reason=TEXT_DIFFERS)
    return make(
        segments=morphs,
        spans=tuple(intervals(item["span"]) for item in segments),
    )


def boundary_tables(parsed_sources_dir: Path) -> dict[str, Path]:
    """Map the boundary sources of Stage 00c to their tables."""
    summary_path = parsed_sources_dir / SUMMARY_FILENAME
    if not summary_path.is_file():
        msg = f"Stage 00c summary is missing: {summary_path}"
        raise ValueError(msg)
    tables = load_yaml(summary_path.read_text(encoding="utf-8"))["tables"]
    return {
        source: parsed_sources_dir / tables[source]["path"]
        for source in sorted(
            sources_with(Capability.BOUNDARIES) & tables.keys()
        )
    }


def _batch_annotation_rows(
    batch: pa.RecordBatch,
) -> Iterator[_AnnotationRow]:
    """Yield annotation rows directly from an Arrow ``RecordBatch``."""
    names = set(batch.schema.names)
    n = batch.num_rows
    forms = cast("list[str]", batch["form"].to_pylist())
    segmentations: Iterable[str] = (
        cast("list[str]", batch["segmentation"].to_pylist())
        if "segmentation" in names
        else repeat("", n)
    )
    inflections: Iterable[tuple[tuple[str, ...], int, str] | None] = (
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
        yield _AnnotationRow(*row)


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
        record: list[_AnnotationRow] = []
        for batch in reader():
            for row in _batch_annotation_rows(batch):
                # The first row of a record is the one with the lemmas.
                if row.inflection is not None and record:
                    annotations.append(annotation_of(source, record))
                    record = []
                record.append(row)
        if record:
            annotations.append(annotation_of(source, record))
    return annotations


def lemma_families(groups: Iterable[tuple[str, ...]]) -> dict[str, str]:
    """Map each lemma to the smallest lemma of its family.

    Lemmas listed together for one form belong to one family, and so do
    the families that share a lemma.
    """
    parent: dict[str, str] = {}

    def find(item: str) -> str:
        parent.setdefault(item, item)
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    for group in groups:
        for lemma in group:
            first, other = find(group[0]), find(lemma)
            parent[max(first, other)] = min(first, other)
    return {lemma: find(lemma) for lemma in list(parent)}


def split_of(family: str) -> str:
    """Return ``eval`` for a held-out family, else ``train``."""
    return EVAL if in_canary_sample(family, EVAL_MODULUS) else TRAIN


def classify(
    annotation: Annotation, found: list[tuple[str, str]]
) -> tuple[str, str]:
    """Return the status of ``annotation`` and the reason for it."""
    if annotation.reason:
        return DEFERRED, annotation.reason
    if not found:
        return NO_HEURISTIC, NOT_IN_STAGE_04
    morphs = MORPH_SEPARATOR.join(annotation.segments).casefold()
    if any(candidate.casefold() == morphs for candidate, _ in found):
        return AGREES, EMPTY_CELL
    return DIFFERS, HEURISTIC_DIFFERS


def keys_of(annotation: Annotation) -> tuple[str, ...]:
    """Return the lemmas that decide the family of ``annotation``."""
    return annotation.lemmas or (annotation.word.lower(),)


def row_of(
    annotation: Annotation,
    split: str,
    alternatives: list[str],
    found: list[tuple[str, str]],
) -> tuple[str, str]:
    """Render ``annotation`` as a table row and its status."""
    status, reason = classify(annotation, found)
    usable = not annotation.reason
    cells = (
        annotation.word,
        LEMMA_SEPARATOR.join(annotation.lemmas) or EMPTY_CELL,
        annotation.pos,
        annotation.features or EMPTY_CELL,
        MORPH_SEPARATOR.join(annotation.segments) if usable else EMPTY_CELL,
        format_spans(annotation.spans) if usable else EMPTY_CELL,
        MORPH_SEPARATOR.join(annotation.labels)
        if any(annotation.labels)
        else EMPTY_CELL,
        str(len(annotation.segments)),
        annotation.source,
        annotation.annotation or EMPTY_CELL,
        annotation.annotator,
        annotation.confidence,
        ALTERNATIVE_SEPARATOR.join(alternatives) or EMPTY_CELL,
        split,
        status,
        reason,
        ALTERNATIVE_SEPARATOR.join(
            f"{morphs}@{origin}" for morphs, origin in found
        )
        or EMPTY_CELL,
    )
    return "\t".join(cells), status


def write_manual_segmentations(
    out_dir: Path,
    annotations: list[Annotation],
    heuristic: Heuristic,
    public_sources: int,
) -> tuple[dict[str, object], dict[str, object]]:
    """Write the manual table; return its summary and the coverage."""
    families = lemma_families(keys_of(item) for item in annotations)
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
        split = splits[keys_of(item)[0]]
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
        text, status = row_of(
            item, split, others, [(m, o) for m, o, _ in known]
        )
        # A cut resting on a closed source stays out of the sample.
        shown, _ = row_of(
            item, split, others, [(m, o) for m, o, public in known if public]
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
        for lemma in keys_of(item):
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


def coverage_of(counts: Counter[str]) -> dict[str, object]:
    """Group the counters of one source by what they count."""

    def pick(prefix: str) -> dict[str, int]:
        return {
            key.removeprefix(prefix): value
            for key, value in sorted(counts.items())
            if key.startswith(prefix)
        }

    return {
        "annotations": counts["annotations"],
        "carried": counts["annotations"] - counts[f"status:{DEFERRED}"],
        "status": pick("status:"),
        "deferred_reasons": pick("reason:"),
        "split": pick("split:"),
    }
