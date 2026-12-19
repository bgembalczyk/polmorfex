"""Functions of the ``manual_segmentations`` step of Stage 04."""

import json
from collections import Counter, defaultdict
from contextlib import ExitStack
from functools import partial
from typing import TYPE_CHECKING, Any

import yaml

from polmorfex.core.constants import EMPTY_CELL
from polmorfex.core.functions import split_tsv_line
from polmorfex.core.io import SampledTsvWriter, read_columns, sample_path_of
from polmorfex.core.morphology import MORPH_SEPARATOR
from polmorfex.core.paths import SUMMARY_FILENAME
from polmorfex.core.sampling import in_canary_sample
from polmorfex.core.source_flags import Capability, sources_with, spec_of
from polmorfex.pipeline.lifted_tables import (
    SEPARATOR,
    escape,
    join_object,
    part,
)
from polmorfex.pipeline.manual_segmentations.annotation import Annotation
from polmorfex.pipeline.manual_segmentations.constants import (
    AGREES,
    ALTERNATIVE_SEPARATOR,
    DEFERRED,
    DIFFERS,
    EVAL,
    EVAL_MODULUS,
    HEURISTIC_DIFFERS,
    INVALID_JSON,
    LEMMA_SEPARATOR,
    MANUAL_COLUMNS,
    MANUAL_SEGMENTATIONS_FILENAME,
    NATIVE_COLUMNS,
    NO_HEURISTIC,
    NO_SPANS,
    NOT_A_PARTITION,
    NOT_IN_STAGE_04,
    PAYLOAD_COLUMN,
    STATUSES,
    TEXT_DIFFERS,
    TRAIN,
)
from polmorfex.pipeline.word_extraction import unescape

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from pathlib import Path

    from polmorfex.pipeline.types import Heuristic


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


def decode_payload(text: str) -> dict[str, Any] | None:
    """Parse the JSON annotation of a row; ``None`` if unusable."""
    try:
        data = json.loads(unescape(text))
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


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


def parse_annotation(source: str, row: tuple[str, ...]) -> Annotation:
    """Turn a native row of Stage 00b into an ``Annotation``."""
    form, lemma, upos, text, payload = row
    lemmas = tuple(
        part.lower() for part in unescape(lemma).split(LEMMA_SEPARATOR) if part
    )
    word = unescape(form)
    data = decode_payload(payload)
    make = partial(
        Annotation,
        source,
        word,
        lemmas,
        upos or EMPTY_CELL,
        spec_of(source).annotation,
        str((data or {}).get("annot_name") or EMPTY_CELL),
        str((data or {}).get("confidence") or EMPTY_CELL),
    )
    if data is None:
        return make(reason=INVALID_JSON)
    raw = data.get("segmentation")
    if not raw:
        return make(reason=NO_SPANS)
    segments = partition(word, raw)
    if segments is None:
        return make(reason=NOT_A_PARTITION)
    morphs = tuple(
        "".join(word[i] for i in sorted(item["span"])) for item in segments
    )
    written = tuple(part.strip() for part in unescape(text).split("+"))
    if [m.casefold() for m in morphs] != [w.casefold() for w in written]:
        return make(reason=TEXT_DIFFERS)
    return make(
        segments=morphs,
        spans=tuple(intervals(item["span"]) for item in segments),
        labels=tuple(
            str(item.get("type") or item.get("label") or "")
            for item in segments
        ),
    )


def boundary_tables(source_words_dir: Path) -> dict[str, Path]:
    """Map the boundary sources of Stage 00b to their native tables."""
    summary_path = source_words_dir / SUMMARY_FILENAME
    if not summary_path.is_file():
        msg = f"Stage 00b summary is missing: {summary_path}"
        raise ValueError(msg)
    tables = yaml.safe_load(summary_path.read_text(encoding="utf-8"))["tables"]
    return {
        source: source_words_dir
        / next(iter(tables[source].values()))["records"]["path"]
        for source in sorted(
            sources_with(Capability.BOUNDARIES) & tables.keys()
        )
    }


def native_rows(path: Path) -> Iterator[tuple[str, ...]]:
    """Yield the native rows of a table, the payload as one text.

    The keys of the payload are columns of Stage 00b; they are put back
    into the escaped JSON text that ``parse_annotation`` reads. Only
    the keys that have a column of their own are read: the ones lifted
    further (``UD_feats``) and those that Stage 00b dropped are not
    needed.
    """
    with path.open(encoding="utf-8") as handle:
        header = split_tsv_line(handle.readline())
    prefix = part(PAYLOAD_COLUMN, "")
    columns = [
        name
        for name in header
        if name.startswith(prefix) and SEPARATOR not in name[len(prefix) :]
    ]
    keys = [name.removeprefix(prefix) for name in columns]
    width = len(NATIVE_COLUMNS)
    for row in read_columns(path, (*NATIVE_COLUMNS, *columns)):
        cells = dict(zip(columns, row[width:], strict=True))
        payload = join_object(cells, PAYLOAD_COLUMN, keys)
        yield (*row[:width], escape(payload))


def read_annotations(source_words_dir: Path) -> list[Annotation]:
    """Read the manual annotations of the boundary sources."""
    return [
        parse_annotation(source, row)
        for source, path in boundary_tables(source_words_dir).items()
        for row in native_rows(path)
    ]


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
