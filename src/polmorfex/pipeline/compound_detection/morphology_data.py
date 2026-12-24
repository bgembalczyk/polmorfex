"""The ``MorphologyData`` class."""

from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.io import (
    TsvSampling,
    read_column_set,
    read_source_masks,
    write_tsv_summary,
)
from polmorfex.core.paths import NO_CUT_FILENAME, STEMS_FILENAME
from polmorfex.pipeline.compound_detection.compound_rows import CompoundRows
from polmorfex.pipeline.compound_detection.word_index import WordIndex
from polmorfex.pipeline.constants import (
    PREFIX_SUFFIX_TABLE,
    PREFIX_TABLE,
    SUFFIX_TABLE,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from polmorfex.pipeline.compound_detection.chain_config import ChainConfig
    from polmorfex.pipeline.compound_detection.compound_paths import (
        CompoundPaths,
    )
    from polmorfex.pipeline.compound_detection.dataclasses import (
        CompoundDetectionOptions,
    )
    from polmorfex.pipeline.types import MorphSplits


@dataclass(frozen=True, slots=True)
class MorphologyData:
    """Morphology data loaded once for compound detection."""

    pref_splits: MorphSplits
    suf_splits: MorphSplits
    per_table: dict[str, int]
    words: set[str]
    known: frozenset[str]
    index: WordIndex
    o_stems: frozenset[str]
    word_stems: frozenset[str]
    masks: dict[str, int]

    @classmethod
    def load(
        cls,
        opts: CompoundDetectionOptions,
    ) -> MorphologyData:
        """Load all morphology data needed for compound detection."""
        # Local import: polmorfex.pipeline.compound_detection.functions
        # imports MorphologyData from this module at module level, so
        # a top-level import would be circular.
        from polmorfex.pipeline.compound_detection.functions import (  # noqa: PLC0415
            load_relation_parents,
            o_combining_stems,
        )

        seg_dir = opts.derivations_seg_dir
        pref_splits, suf_splits, per_table = cls._load_splits(opts)
        words = set(pref_splits) | set(suf_splits)

        masks: defaultdict[str, int] = defaultdict(int)
        for name in (PREFIX_TABLE, SUFFIX_TABLE, PREFIX_SUFFIX_TABLE):
            for (word,), mask in read_source_masks(
                seg_dir / name, ("word",)
            ).items():
                masks[word] |= mask

        known = frozenset(
            words | read_column_set(seg_dir / NO_CUT_FILENAME, "word")
        )
        index = WordIndex(
            pref_splits=pref_splits,
            suf_splits=suf_splits,
            known=known,
            parents_02=load_relation_parents(opts.word_relations_dir),
        )

        all_stems = read_column_set(seg_dir / STEMS_FILENAME, "morph")
        word_stems = frozenset(all_stems & known)
        o_stems = word_stems | o_combining_stems(
            seg_dir, all_stems, opts.min_stem_length
        )

        return cls(
            pref_splits=pref_splits,
            suf_splits=suf_splits,
            per_table=per_table,
            words=words,
            known=known,
            index=index,
            o_stems=o_stems,
            word_stems=word_stems,
            masks=dict(masks),
        )

    @classmethod
    def _load_splits(
        cls,
        opts: CompoundDetectionOptions,
    ) -> tuple[
        MorphSplits,
        MorphSplits,
        dict[str, int],
    ]:
        """Read the prefix/suffix splits and count words per table."""
        # Local import: polmorfex.pipeline.compound_detection.functions
        # imports MorphologyData from this module at module level, so
        # a top-level import would be circular.
        from polmorfex.pipeline.compound_detection.functions import (  # noqa: PLC0415
            read_prefix_suffix_splits,
            read_splits,
        )

        seg_dir = opts.derivations_seg_dir
        pref_splits = read_splits(seg_dir / PREFIX_TABLE)
        suf_splits = read_splits(seg_dir / SUFFIX_TABLE)
        per_table = {
            PREFIX_TABLE: len(pref_splits),
            SUFFIX_TABLE: len(suf_splits),
        }
        both_path = seg_dir / PREFIX_SUFFIX_TABLE
        both_count = read_prefix_suffix_splits(
            both_path, pref_splits, suf_splits
        )
        if both_count or both_path.is_file():
            per_table[PREFIX_SUFFIX_TABLE] = both_count
        return pref_splits, suf_splits, per_table

    def scan_words(
        self,
        ordered: Sequence[str],
        configs: tuple[ChainConfig, ChainConfig],
    ) -> CompoundRows:
        """Find compound rows for every word, for both configs."""
        # Local import: polmorfex.pipeline.compound_detection.functions
        # imports MorphologyData from this module at module level, so
        # a top-level import would be circular.
        from polmorfex.pipeline.compound_detection.functions import (  # noqa: PLC0415
            process_word_for_compounds,
        )

        compounds_o: list[str] = []
        compounds_other: list[str] = []
        for word in ordered:
            boundaries = self.index.boundaries_for(word)
            row_o, row_other = process_word_for_compounds(
                word,
                self.masks.get(word, 0),
                boundaries,
                configs,
                self.suf_splits,
            )
            if row_o is not None:
                compounds_o.append(row_o)
            if row_other is not None:
                compounds_other.append(row_other)
        return CompoundRows(
            compounds_o=compounds_o, compounds_other=compounds_other
        )

    def write_words_table(
        self,
        paths: CompoundPaths,
        sampling: TsvSampling,
        ordered: Sequence[str],
    ) -> dict[str, object]:
        """Write the words list table; return its summary."""
        return write_tsv_summary(
            paths.out,
            paths.words_path,
            ["word"],
            ((word, self.masks.get(word, 0)) for word in ordered),
            sampling,
        )

    def summary_section(self, compounds: dict[str, int]) -> dict[str, object]:
        """Return the summary entries derived from morphology data."""
        return {
            "words_per_table": self.per_table,
            "compounds": compounds,
            "stems_that_are_words": len(self.word_stems),
            "o_combining_stems": len(self.o_stems - self.word_stems),
        }
