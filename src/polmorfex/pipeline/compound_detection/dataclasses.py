"""Dataclasses of the ``compound_detection`` stage."""

from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from polmorfex.core.constants import SAMPLE_MODULUS
from polmorfex.core.io import (
    TsvSampling,
    prepare_output_dir,
    read_column_set,
    read_source_masks,
    write_tsv_summary,
)
from polmorfex.core.morphology import (
    INTERFIXES,
    O_INTERFIX,
    SplitReason,
    split_prefix,
    split_suffix,
)
from polmorfex.core.paths import (
    COMPOUNDS_O_FILENAME,
    DEFAULT_COMPOUNDS_DIR,
    DEFAULT_DERIVATIONAL_SEG_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_WORD_RELATIONS_DIR,
    NO_CUT_FILENAME,
    STEMS_FILENAME,
)
from polmorfex.pipeline.constants import (
    COMPOUND_COLUMNS,
    PREFIX_SUFFIX_TABLE,
    PREFIX_TABLE,
    SUFFIX_TABLE,
)

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

# Local type aliases to avoid circular imports
if TYPE_CHECKING:
    ParentRel = tuple[str, str, str]  # base_lemma, morpheme, affix_type
    Chain = tuple[int, int, tuple[str, ...]]  # start, end, chain parts


@dataclass(frozen=True, slots=True)
class Boundaries:
    """Frozen boundary positions collected for one word."""

    pref_ends: frozenset[int]
    suf_starts: frozenset[int]
    pref_cuts: frozenset[int]
    suf_at: dict[int, frozenset[str]]
    direct_cuts: tuple[tuple[str, int], ...]

    def valid_chain_end(
        self,
        start: int,
        end: int,
        parts: tuple[str, ...],
        suf_splits: dict[str, tuple[str, str]],
    ) -> bool:
        """Check 03b/02 boundary and cut alignment for a candidate."""
        if end not in self.suf_starts:
            return False

        pos = start
        chain_bounds = {start, end}
        for part in parts:
            pos += len(part)
            chain_bounds.add(pos)

        last_stem = parts[-1]
        last_start = end - len(last_stem)
        for direct_kind, direct_cut in self.direct_cuts:
            if not (start < direct_cut < end) or direct_cut in chain_bounds:
                continue
            if direct_kind != "suffix" or not (last_start < direct_cut < end):
                return False
            split = suf_splits.get(last_stem)
            if split is None or len(split[0]) != direct_cut - last_start:
                return False
        return True

    def interfix_allowed(
        self,
        word: str,
        interfix: str,
        start: int,
        end: int,
    ) -> bool:
        """Return True if ``interfix`` fits at ``end`` of a part."""
        if not word.startswith(interfix, end):
            return False
        if end in self.pref_cuts and end > start:
            return False
        return not (
            interfix
            and any(
                morph.startswith(interfix)
                for morph in self.suf_at.get(end, ())
            )
        )


@dataclass(slots=True)
class BoundaryAcc:
    """Mutable accumulator of the boundaries of one word."""

    pref_ends: set[int]
    suf_starts: set[int]
    pref_cuts: set[int]
    suf_at: defaultdict[int, set[str]]

    def expand(
        self, state: tuple[str, int, int], index: WordIndex
    ) -> list[tuple[str, int, int]]:
        """Follow the known splits one step from ``state``."""
        cur, off, end = state
        next_states: list[tuple[str, int, int]] = []
        if cur in index.pref_splits:
            head, tail = index.pref_splits[cur]
            new_off = off + len(head)
            self.pref_ends.add(new_off)
            self.pref_cuts.add(new_off)
            next_states.append((tail, new_off, end))
        if cur in index.suf_splits:
            head, tail = index.suf_splits[cur]
            cut_pos = off + len(head)
            self.suf_starts.add(cut_pos)
            self.suf_at[cut_pos].add(tail)
            if head in index.known:
                next_states.append((head, off, cut_pos))
        for base, morph, atype in index.parents_02.get(cur, ()):
            if atype == "prefix":
                split = split_prefix(cur, base, morph)
                if not isinstance(split, SplitReason):
                    new_off = off + split[0]
                    self.pref_ends.add(new_off)
                    self.pref_cuts.add(new_off)
                    next_states.append((base, new_off, end))
            elif atype == "suffix":
                split = split_suffix(cur, base, morph)
                if not isinstance(split, SplitReason):
                    cut_pos = off + split[0]
                    self.suf_starts.add(cut_pos)
                    self.suf_at[cut_pos].add(morph)
                    next_states.append((base, off, off + len(base)))
        return next_states


def pick_longer(best: Chain | None, candidate: Chain) -> Chain:
    """Return the longer chain; ``best`` wins a tie."""
    if best is None or candidate[1] - candidate[0] > best[1] - best[0]:
        return candidate
    return best


@dataclass(frozen=True, slots=True)
class ChainConfig:
    """Stems and limits used to find a compound chain."""

    first_stems: frozenset[str]
    last_stems: frozenset[str]
    continue_stems: frozenset[str]
    interfixes: tuple[str, ...]
    min_stem_length: int

    def find_chain(
        self,
        word: str,
        boundaries: Boundaries,
        suf_splits: dict[str, tuple[str, str]],
    ) -> Chain | None:
        """Return the longest morphologically aligned interfix chain."""
        if not self.interfixes or not any(
            interfix in word for interfix in self.interfixes
        ):
            return None
        best: Chain | None = None

        def walk(start: int, at: int, parts: tuple[str, ...]) -> None:
            nonlocal best
            for end in range(at + self.min_stem_length, len(word) + 1):
                seg = word[at:end]
                if (
                    parts
                    and seg in self.last_stems
                    and boundaries.valid_chain_end(
                        start, end, (*parts, seg), suf_splits
                    )
                ):
                    best = pick_longer(best, (start, end, (*parts, seg)))
                allowed = (
                    self.first_stems if not parts else self.continue_stems
                )
                if seg not in allowed:
                    continue
                for interfix in self.interfixes:
                    if boundaries.interfix_allowed(word, interfix, start, end):
                        walk(
                            start, end + len(interfix), (*parts, seg, interfix)
                        )

        for start in sorted(boundaries.pref_ends):
            if start < len(word):
                walk(start, start, ())
        return best

    @classmethod
    def for_o(
        cls,
        word_stems: frozenset[str],
        o_stems: frozenset[str],
        min_stem_length: int,
    ) -> ChainConfig:
        """Config for chains through the -o- interfix."""
        return cls(
            first_stems=o_stems,
            last_stems=word_stems,
            continue_stems=o_stems | word_stems,
            interfixes=(O_INTERFIX,),
            min_stem_length=min_stem_length,
        )

    @classmethod
    def for_other_interfixes(
        cls,
        word_stems: frozenset[str],
        min_stem_length: int,
        zero_interfix: Literal[True, False],
    ) -> ChainConfig:
        """Config for chains through interfixes other than -o-."""
        other_interfixes = tuple(
            "" if interfix == "0" else interfix
            for interfix in INTERFIXES
            if interfix != O_INTERFIX and (interfix != "0" or zero_interfix)
        )
        return cls(
            first_stems=word_stems,
            last_stems=word_stems,
            continue_stems=word_stems,
            interfixes=other_interfixes,
            min_stem_length=min_stem_length,
        )


def build_chain_configs(
    word_stems: frozenset[str],
    o_stems: frozenset[str],
    min_stem_length: int,
    zero_interfix: Literal[True, False],
) -> tuple[ChainConfig, ChainConfig]:
    """Prepare the -o- config and the remaining-interfix config."""
    return (
        ChainConfig.for_o(word_stems, o_stems, min_stem_length),
        ChainConfig.for_other_interfixes(
            word_stems, min_stem_length, zero_interfix
        ),
    )


@dataclass(frozen=True, slots=True)
class CompoundDetectionOptions:
    """Paths and parameters for compound detection."""

    derivations_seg_dir: Path = DEFAULT_DERIVATIONAL_SEG_DIR
    word_relations_dir: Path | None = DEFAULT_WORD_RELATIONS_DIR
    output_dir: Path = DEFAULT_COMPOUNDS_DIR
    sources_dir: Path = DEFAULT_SOURCES_DIR
    sample_modulus: int = SAMPLE_MODULUS
    min_stem_length: int = 3
    zero_interfix: bool = False


@dataclass(frozen=True, slots=True)
class CompoundDetectionResult:
    """Summary of a completed compound detection."""

    words_path: Path
    compounds_o_path: Path
    compounds_other_path: Path
    summary_path: Path
    words: dict[str, int]
    compounds: dict[str, int]
    elapsed_seconds: float

    @classmethod
    def from_run(
        cls,
        paths: CompoundPaths,
        morph: MorphologyData,
        ordered: Sequence[str],
        rows: CompoundRows,
        elapsed_seconds: float,
    ) -> CompoundDetectionResult:
        """Assemble the result of a completed compound detection."""
        return cls(
            words_path=paths.words_path,
            compounds_o_path=paths.compounds_o_path,
            compounds_other_path=paths.compounds_other_path,
            summary_path=paths.summary_path,
            words=morph.per_table | {"total": len(ordered)},
            compounds=rows.counts(),
            elapsed_seconds=elapsed_seconds,
        )


@dataclass(frozen=True, slots=True)
class WordIndex:
    """Known splits and parent relations of the words, for lookup."""

    pref_splits: dict[str, tuple[str, str]]
    suf_splits: dict[str, tuple[str, str]]
    known: frozenset[str]
    parents_02: dict[str, tuple[ParentRel, ...]]

    def boundaries_for(self, word: str) -> Boundaries:
        """Gather valid boundaries of ``word`` from Stage 03b and 02."""
        acc = BoundaryAcc(
            pref_ends={0},
            suf_starts={len(word)},
            pref_cuts=set(),
            suf_at=defaultdict(set),
        )

        direct_cuts: list[tuple[str, int]] = []
        if word in self.pref_splits:
            direct_cuts.append(("prefix", len(self.pref_splits[word][0])))
        if word in self.suf_splits:
            direct_cuts.append(("suffix", len(self.suf_splits[word][0])))

        initial = (word, 0, len(word))
        visited: set[tuple[str, int, int]] = {initial}
        queue: list[tuple[str, int, int]] = [initial]
        while queue:
            state = queue.pop()
            for nxt in acc.expand(state, self):
                if nxt not in visited:
                    visited.add(nxt)
                    queue.append(nxt)

        return Boundaries(
            pref_ends=frozenset(acc.pref_ends),
            suf_starts=frozenset(acc.suf_starts),
            pref_cuts=frozenset(acc.pref_cuts),
            suf_at={
                pos: frozenset(morphs) for pos, morphs in acc.suf_at.items()
            },
            direct_cuts=tuple(direct_cuts),
        )


@dataclass(frozen=True, slots=True)
class CompoundPaths:
    """Output paths prepared for the compound detection tables."""

    out: Path
    words_path: Path
    summary_path: Path
    compounds_o_path: Path
    compounds_other_path: Path

    @classmethod
    def prepare(cls, opts: CompoundDetectionOptions) -> CompoundPaths:
        """Prepare output directories and return paths."""
        out = opts.output_dir
        summary_path = prepare_output_dir(out)
        paths = cls(
            out=out,
            words_path=out / "words.tsv",
            summary_path=summary_path,
            compounds_o_path=out / COMPOUNDS_O_FILENAME,
            compounds_other_path=out / "deferred" / "compounds_other.tsv",
        )
        # Clean up existing files
        (out / "compounds.tsv").unlink(missing_ok=True)
        (out / "compounds_other.tsv").unlink(missing_ok=True)
        return paths


@dataclass(frozen=True, slots=True)
class MorphologyData:
    """Morphology data loaded once for compound detection."""

    pref_splits: dict[str, tuple[str, str]]
    suf_splits: dict[str, tuple[str, str]]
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
        # Local import: the stage functions import this module at
        # module level, so a top-level import would be circular.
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
        dict[str, tuple[str, str]],
        dict[str, tuple[str, str]],
        dict[str, int],
    ]:
        """Read the prefix/suffix splits and count words per table."""
        # Local import: the stage functions import this module at
        # module level, so a top-level import would be circular.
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
        # Local import: the stage functions import this module at
        # module level, so a top-level import would be circular.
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


@dataclass(frozen=True, slots=True)
class CompoundRows:
    """Compound rows found for the two interfix configurations."""

    compounds_o: list[str]
    compounds_other: list[str]

    def counts(self) -> dict[str, int]:
        """Count rows per group, keeping the table key order."""
        return {
            "o": len(self.compounds_o),
            "other": len(self.compounds_other),
        }

    def write_tables(
        self,
        paths: CompoundPaths,
        sampling: TsvSampling,
    ) -> dict[str, dict[str, object]]:
        """Write both compound tables; return their summaries."""
        columns = [*COMPOUND_COLUMNS, "sources"]
        return {
            "compounds_o": write_tsv_summary(
                paths.out,
                paths.compounds_o_path,
                columns,
                self.compounds_o,
                sampling,
            ),
            "compounds_other": write_tsv_summary(
                paths.out,
                paths.compounds_other_path,
                columns,
                self.compounds_other,
                sampling,
            ),
        }
