"""The merged word table of the ``words`` stage."""

from contextlib import ExitStack
from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.filters import WORD_LIST_FILTERS
from polmorfex.core.io import SampledTsvWriter, sample_path_of
from polmorfex.core.paths import WORDS_DIRNAME
from polmorfex.core.sampling import in_canary_sample

if TYPE_CHECKING:
    from collections import Counter
    from collections.abc import Callable

    from polmorfex.pipeline.types import Removed
    from polmorfex.pipeline.words.dataclasses import WordsOptions


@dataclass(frozen=True, slots=True)
class MergedWords:
    """The merged word table, with what was counted and removed."""

    table: dict[str, object]
    sample_rows: int
    stats: Counter[str]
    removed: Removed

    @classmethod
    def build(
        cls,
        builder: Callable[[], MergedWords],
    ) -> MergedWords:
        """Build ``MergedWords`` using the selected engine."""
        return builder()

    @property
    def total_words(self) -> int:
        """Return the number of accepted words written to the table."""
        rows = self.table["rows"]
        if not isinstance(rows, int):
            msg = f"Table 'rows' is not an int: {rows!r}"
            raise TypeError(msg)
        return rows

    @property
    def total_removed(self) -> int:
        """Return the number of unique words removed by filters."""
        return len({row[0] for rows in self.removed.values() for row in rows})

    def write_removed_tables(
        self, opts: WordsOptions
    ) -> list[dict[str, object]]:
        """Write each filter's removed words; return summaries."""
        out = opts.output_dir
        rule_summaries: list[dict[str, object]] = []
        for rule in WORD_LIST_FILTERS:
            rows = sorted(self.removed[rule.name])
            path = out / "removed" / f"{rule.name}.tsv"
            with ExitStack() as stack:
                table = SampledTsvWriter(
                    stack,
                    (path, sample_path_of(path)),
                    ("word", "sources"),
                    public_sources=0,
                )
                for word, sources, shown in rows:
                    table.write_raw_public(
                        f"{word}\t{sources}",
                        f"{word}\t{shown}" if shown else None,
                        sampled=in_canary_sample(word, opts.sample_modulus),
                        key=word,
                    )
            rule_summaries.append(
                {
                    "name": rule.name,
                    "description": rule.description,
                    "removed_count": len(rows),
                    **table.summary(out),
                }
            )
        return rule_summaries

    def summary(
        self,
        rule_summaries: list[dict[str, object]],
        counts_by_prefix: Callable[[Counter[str], str], dict[str, int]],
    ) -> dict[str, object]:
        """Build the ``SUMMARY.yaml`` content of the stage."""
        return {
            "stage": WORDS_DIRNAME,
            "description": (
                "Every unique lowercased word of every source, with the "
                "metadata of all sources merged: one column per kind of "
                "information, values joined by '|'."
            ),
            "tables": {"words": self.table},
            "stats": {
                "total_words": self.total_words,
                "words_listed_as_lemma": self.stats["lemmas"],
                "total_removed_unique": self.total_removed,
                "per_source": counts_by_prefix(self.stats, "source:"),
                "only_in_source": counts_by_prefix(self.stats, "only:"),
            },
            "removed": {"rules": rule_summaries},
        }
