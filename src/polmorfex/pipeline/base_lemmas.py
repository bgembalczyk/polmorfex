"""Collect the base lemmas from the stage 01 word list."""

import time
from collections import Counter
from contextlib import ExitStack
from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.io import (
    SampledTsvWriter,
    load_lemma_masks,
    prepare_output_dir,
    sample_path_of,
    write_summary_yaml,
)
from polmorfex.core.paths import (
    BASE_LEMMAS_DIRNAME,
    DEFAULT_BASE_LEMMAS_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_WORDS_DIR,
    LEMMAS_FILENAME,
    WORDS_FILENAME,
)
from polmorfex.core.sampling import DEFAULT_SAMPLE_MODULUS, in_canary_sample
from polmorfex.core.source_flags import (
    LEMMA_SOURCES,
    flag_columns,
    format_flags,
    public_source_mask,
    source_names,
)

if TYPE_CHECKING:
    from pathlib import Path

_ITEM_COLUMN = "lemma"


@dataclass(frozen=True, slots=True)
class BaseLemmasOptions:
    """Paths and parameters for the base-lemma collection."""

    words_dir: Path = DEFAULT_WORDS_DIR
    sources_dir: Path = DEFAULT_SOURCES_DIR
    output_dir: Path = DEFAULT_BASE_LEMMAS_DIR
    sample_modulus: int = DEFAULT_SAMPLE_MODULUS


@dataclass(frozen=True, slots=True)
class BaseLemmasResult:
    """Summary of a completed base-lemma collection."""

    data_path: Path
    sample_path: Path
    summary_path: Path
    total_unique: int
    sample_rows: int
    elapsed_seconds: float


def collect_base_lemmas(
    options: BaseLemmasOptions | None = None,
) -> BaseLemmasResult:
    """Write the words that lemma sources list as lemmas."""
    t0 = time.perf_counter()
    opts = options if options is not None else BaseLemmasOptions()
    items = load_lemma_masks(opts.words_dir / WORDS_FILENAME)

    summary_path = prepare_output_dir(opts.output_dir)
    data_path = opts.output_dir / LEMMAS_FILENAME
    sample_path = sample_path_of(opts.output_dir / LEMMAS_FILENAME)

    per_source: Counter[str] = Counter()
    by_source_count: Counter[int] = Counter()
    by_combination: Counter[int] = Counter()
    with ExitStack() as stack:
        table = SampledTsvWriter(
            stack,
            (data_path, sample_path),
            [_ITEM_COLUMN, *flag_columns(LEMMA_SOURCES)],
            public_sources=public_source_mask(opts.sources_dir),
            compact=(_ITEM_COLUMN,),
        )
        for item, mask in sorted(items.items()):
            by_source_count[mask.bit_count()] += 1
            by_combination[mask] += 1
            per_source.update(source_names(mask))
            table.write(
                (item, *format_flags(mask, LEMMA_SOURCES).split("\t")),
                sampled=in_canary_sample(item, opts.sample_modulus),
            )

    files = table.summary(opts.output_dir)
    sample = files.pop("sample_file")
    write_summary_yaml(
        summary_path,
        {
            "stage": BASE_LEMMAS_DIRNAME,
            "mode": "lemmas",
            "description": (
                "Words of the stage 01 list that the "
                f"{len(LEMMA_SOURCES)} lemma sources list as lemmas."
            ),
            "output_file": files,
            "sample_file": sample,
            "stats": {
                "total_unique": len(items),
                "per_source": {
                    source.source_id: per_source[source.source_id]
                    for source in LEMMA_SOURCES
                },
                "by_source_count": {
                    str(k): by_source_count[k] for k in sorted(by_source_count)
                },
                "by_source_combination": {
                    "+".join(source_names(mask)): count
                    for mask, count in by_combination.most_common()
                },
            },
        },
    )

    return BaseLemmasResult(
        data_path=data_path,
        sample_path=sample_path,
        summary_path=summary_path,
        total_unique=len(items),
        sample_rows=table.sample_rows,
        elapsed_seconds=round(time.perf_counter() - t0, 2),
    )
