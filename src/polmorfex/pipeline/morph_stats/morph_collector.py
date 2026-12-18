"""The ``MorphCollector`` class."""

from collections import Counter, defaultdict
from contextlib import ExitStack
from sys import intern
from typing import TYPE_CHECKING

from polmorfex.core.constants import EMPTY_CELL
from polmorfex.core.io import (
    SampledTsvWriter,
    TsvSampling,
    sample_path_of,
    write_tsv_summary,
)
from polmorfex.core.morphology import (
    ZERO_ENDING,
)
from polmorfex.core.paths import STEMS_FILENAME
from polmorfex.core.sampling import DEFAULT_SAMPLE_MODULUS, in_canary_sample
from polmorfex.core.source_flags import (
    SourceFlag,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence
    from pathlib import Path

    from polmorfex.pipeline.morph_stats.base_morph_stats import BaseMorphStats
    from polmorfex.pipeline.morph_stats.deriv_pos_index import DerivPosIndex
    from polmorfex.pipeline.morph_stats.morph_piece import MorphPiece
    from polmorfex.pipeline.morph_stats.word_record import WordRecord
from polmorfex.pipeline.morph_stats._record_context import _RecordContext
from polmorfex.pipeline.morph_stats.clitic_stats import CliticStats
from polmorfex.pipeline.morph_stats.constants import (
    CLITIC_COLUMNS,
    DERIV_ONLY_SOURCES,
    ENDING_COLUMNS,
    INFL_SOURCES,
    INTERFIX_COLUMNS,
    INTERFIX_EXAMPLE_LIMIT,
    MIN_MULTI_ROLES,
    MORPH_ROLES_COLUMNS,
    PREFIX_COLUMNS,
    ROLE_ORDER,
    SEPARATOR_COLUMNS,
    STEM_COLUMNS,
    SUFFIX_COLUMNS,
    TOP_PATTERNS,
)
from polmorfex.pipeline.morph_stats.ending_stats import EndingStats
from polmorfex.pipeline.morph_stats.functions import (
    _add_gram_classes,
    _ending_stem,
    _format_counter,
    _format_examples,
    _other_roles,
)
from polmorfex.pipeline.morph_stats.interfix_stats import InterfixStats
from polmorfex.pipeline.morph_stats.prefix_stats import PrefixStats
from polmorfex.pipeline.morph_stats.separator_stats import SeparatorStats
from polmorfex.pipeline.morph_stats.stem_stats import StemStats
from polmorfex.pipeline.morph_stats.suffix_stats import SuffixStats


class MorphCollector:
    """Accumulate per-morph stats and write morph inventory tables."""

    def __init__(
        self,
        base_lemmas: set[str],
        deriv_pos: DerivPosIndex,
        public_sources: int,
    ) -> None:
        """Initialize empty morph stat accumulators."""
        self.base_lemmas = base_lemmas
        self.deriv_pos = deriv_pos
        self.public_sources = public_sources
        self.prefixes: defaultdict[str, PrefixStats] = defaultdict(PrefixStats)
        self.suffixes: defaultdict[str, SuffixStats] = defaultdict(SuffixStats)
        self.interfixes: defaultdict[str, InterfixStats] = defaultdict(
            InterfixStats
        )
        self.separators: defaultdict[str, SeparatorStats] = defaultdict(
            SeparatorStats
        )
        self.clitics: defaultdict[str, CliticStats] = defaultdict(CliticStats)
        self.endings: defaultdict[str, EndingStats] = defaultdict(EndingStats)
        self.stems: defaultdict[str, StemStats] = defaultdict(StemStats)
        self.by_analysis_source: Counter[str] = Counter()
        self.by_morph_count: Counter[int] = Counter()
        self.by_morph_pattern: Counter[str] = Counter()
        self.total_rows = 0
        self.citation_rows = 0
        self.nkjp1m_rows = 0
        self.nkjp1m_freq_total = 0
        self.unique_words = 0
        self.dual_analysis_words = 0
        self.multi_role_morphs = 0
        self._last_word = ""
        self._last_word_counted_dual = False

    def _build_record_context(self, rec: WordRecord) -> _RecordContext:
        in_nkjp = bool(rec.source_mask & SourceFlag.NKJP1M)
        word_prefixes = [
            intern(p.morph) for p in rec.pieces if p.role == "prefix"
        ]
        word_suffixes = [
            intern(p.morph) for p in rec.pieces if p.role == "suffix"
        ]
        word_endings = [
            intern(p.morph) for p in rec.pieces if p.role == "ending"
        ]
        if rec.zero_ending:
            word_endings.append(ZERO_ENDING)
        return _RecordContext(
            rec=rec,
            example=(
                0 if in_nkjp else 1,
                -rec.nkjp1m_freq,
                len(rec.word),
                rec.morphs_str(),
                rec.source_mask,
            ),
            in_nkjp=in_nkjp,
            is_compound="compound" in rec.analysis_source,
            is_adverb="adverb" in rec.analysis_source,
            is_infl=rec.analysis_source in INFL_SOURCES,
            is_deriv_only=rec.analysis_source in DERIV_ONLY_SOURCES,
            is_uninflected=rec.analysis_source == "03d_uninflected",
            word_prefixes=word_prefixes,
            word_suffixes=word_suffixes,
            word_endings=word_endings,
        )

    def _update_word_counters(self, rec: WordRecord, *, in_nkjp: bool) -> None:
        self.total_rows += 1
        if rec.word != self._last_word:
            self.unique_words += 1
            self._last_word = rec.word
            self._last_word_counted_dual = False
        elif not self._last_word_counted_dual:
            self.dual_analysis_words += 1
            self._last_word_counted_dual = True
        if rec.is_citation:
            self.citation_rows += 1
        if in_nkjp:
            self.nkjp1m_rows += 1
        self.nkjp1m_freq_total += rec.nkjp1m_freq
        self.by_analysis_source[rec.analysis_source] += 1
        self.by_morph_count[len(rec.pieces)] += 1
        self.by_morph_pattern[rec.types_str()] += 1

    def record(self, rec: WordRecord) -> None:
        """Update global and per-morph stats from one ``WordRecord``."""
        rctx = self._build_record_context(rec)
        self._update_word_counters(rec, in_nkjp=rctx.in_nkjp)
        if rec.zero_ending:
            stem = rec.pieces[-1].morph if rec.pieces else None
            self._record_ending_occurrence(ZERO_ENDING, stem, rctx)
        for idx, piece in enumerate(rec.pieces):
            if piece.role == "prefix":
                self._record_prefix(idx, piece, rctx)
            elif piece.role == "suffix":
                self._record_suffix(idx, piece, rctx)
            elif piece.role == "interfix":
                self._record_interfix(idx, piece, rctx)
            elif piece.role == "separator":
                self._record_separator(idx, piece, rctx)
            elif piece.role == "clitic":
                self._record_clitic(piece, rctx)
            elif piece.role == "ending":
                stem = _ending_stem(idx, rec.pieces)
                self._record_ending_occurrence(intern(piece.morph), stem, rctx)
            else:
                self._record_stem(idx, piece, rctx)

    def _record_prefix(
        self,
        idx: int,
        piece: MorphPiece,
        rctx: _RecordContext,
    ) -> None:
        rec = rctx.rec
        st = self.prefixes[intern(piece.morph)]
        st.record_common(rctx)
        if piece.origin == "inflectional":
            st.kinds.add("inflectional")
            st.infl_words += 1
        else:
            st.kinds.add("derivational")
            st.deriv_lemmas.add(rec.base_lemma)
            if piece.origin == "propagated":
                st.propagated_words += 1
        if rctx.is_adverb:
            st.adverb_words += 1
        if rctx.is_compound:
            st.compound_words += 1
        if idx + 1 < len(rec.pieces):
            st.next_morphs.add(rec.pieces[idx + 1].morph)

    def _record_suffix(
        self,
        idx: int,
        piece: MorphPiece,
        rctx: _RecordContext,
    ) -> None:
        rec = rctx.rec
        st = self.suffixes[intern(piece.morph)]
        st.record_common(rctx)
        if piece.origin == "adverbial":
            st.kinds.add("adverbial")
            st.adverb_words += 1
        elif piece.origin == "derivational_clipped":
            st.kinds.add("derivational_clipped")
            st.deriv_lemmas.add(rec.base_lemma)
            if rctx.is_adverb:
                st.adverb_words += 1
            else:
                st.propagated_words += 1
        else:
            st.kinds.add("derivational")
            st.deriv_lemmas.add(rec.base_lemma)
            if piece.origin == "propagated":
                st.propagated_words += 1
            if rctx.is_adverb:
                st.adverb_words += 1
        if piece.canonical:
            st.canonical_forms.add(intern(piece.canonical))
        if rctx.is_compound:
            st.compound_words += 1
        if idx > 0:
            st.prev_morphs.add(rec.pieces[idx - 1].morph)

    def _record_interfix(
        self,
        idx: int,
        piece: MorphPiece,
        rctx: _RecordContext,
    ) -> None:
        rec = rctx.rec
        st = self.interfixes[intern(piece.morph)]
        st.record_common(rctx, example_limit=INTERFIX_EXAMPLE_LIMIT)
        st.compound_lemmas.add(rec.base_lemma)
        if rctx.is_infl or rctx.is_adverb:
            st.propagated_words += 1
        if idx > 0:
            st.left_stems.add(rec.pieces[idx - 1].morph)
        if idx + 1 < len(rec.pieces):
            st.right_stems.add(rec.pieces[idx + 1].morph)

    def _record_separator(
        self,
        idx: int,
        piece: MorphPiece,
        rctx: _RecordContext,
    ) -> None:
        rec = rctx.rec
        st = self.separators[intern(piece.morph)]
        st.record_common(rctx)
        if idx > 0:
            st.stems.add(rec.pieces[idx - 1].morph)
        if idx + 1 < len(rec.pieces):
            st.endings.add(rec.pieces[idx + 1].morph)

    def _record_clitic(
        self,
        piece: MorphPiece,
        rctx: _RecordContext,
    ) -> None:
        rec = rctx.rec
        st = self.clitics[intern(piece.morph)]
        st.record_common(rctx)
        for p in rec.pieces:
            if p.role == "stem":
                st.stems.add(p.morph)
            elif p.role == "ending":
                st.endings.add(p.morph)
        _add_gram_classes(st.gram_classes, rec.tags)

    def _record_ending_occurrence(
        self,
        ending: str,
        stem: str | None,
        rctx: _RecordContext,
    ) -> None:
        rec = rctx.rec
        st = self.endings[ending]
        st.record_common(rctx)
        if rec.is_citation:
            st.citation_words += 1
        else:
            st.inflected_words += 1
        if stem is not None:
            st.stems.add(stem)
        if rec.has_infl_prefix:
            st.prefixed_words += 1
        _add_gram_classes(st.gram_classes, rec.tags)

    def _record_stem(
        self,
        idx: int,
        piece: MorphPiece,
        rctx: _RecordContext,
    ) -> None:
        rec = rctx.rec
        st = self.stems[piece.morph]
        st.record_common(rctx)
        if rctx.is_infl:
            st.infl_words += 1
        elif rctx.is_deriv_only:
            st.deriv_only_words += 1
        elif rctx.is_adverb:
            st.adverb_words += 1
        elif rctx.is_uninflected:
            st.uninflected_words += 1
        if (
            idx + 1 < len(rec.pieces)
            and rec.pieces[idx + 1].role == "interfix"
        ):
            st.compound_left_words += 1
        if idx > 0 and rec.pieces[idx - 1].role == "interfix":
            st.compound_right_words += 1
        st.prefixes.update(rctx.word_prefixes)
        st.suffixes.update(rctx.word_suffixes)
        st.endings.update(rctx.word_endings)

    def _role_sets(self) -> dict[str, set[str]]:
        return {
            "prefix": set(self.prefixes),
            "stem": set(self.stems),
            "interfix": set(self.interfixes),
            "suffix": set(self.suffixes),
            "ending": {m for m in self.endings if m != ZERO_ENDING},
            "clitic": set(self.clitics),
        }

    def _deriv_pos_counts(
        self,
        lemmas: Iterable[str],
    ) -> tuple[str, str]:
        src: Counter[str] = Counter()
        tgt: Counter[str] = Counter()
        for lemma in lemmas:
            for tag in self.deriv_pos.source_pos.get(lemma, ()):
                src[tag] += 1
            for tag in self.deriv_pos.target_pos.get(lemma, ()):
                tgt[tag] += 1
        return _format_counter(src), _format_counter(tgt)

    def write_morph_tables(
        self,
        output_dir: Path,
        stem_sample_modulus: int,
    ) -> tuple[dict[str, dict[str, object]], dict[str, object]]:
        """Write all eight morph tables and return summary metadata."""
        role_sets = self._role_sets()
        tables: dict[str, dict[str, object]] = {
            "prefixes": self._write_prefixes(output_dir, role_sets),
            "suffixes": self._write_suffixes(output_dir, role_sets),
            "interfixes": self._write_interfixes(output_dir, role_sets),
            "separators": self._write_separators(output_dir),
            "clitics": self._write_clitics(output_dir, role_sets),
            "endings": self._write_endings(output_dir, role_sets),
            "stems": self._write_stems(
                output_dir, role_sets, stem_sample_modulus
            ),
            "morph_roles": self._write_morph_roles(output_dir, role_sets),
        }
        inventory = self._build_inventory(role_sets)
        return tables, inventory

    def _write_role_table(
        self,
        path: Path,
        columns: Sequence[str],
        rows: Iterable[str],
        stats: Mapping[str, BaseMorphStats],
        modulus: int = DEFAULT_SAMPLE_MODULUS,
    ) -> dict[str, object]:
        with ExitStack() as stack:
            table = SampledTsvWriter(
                stack,
                (path, sample_path_of(path)),
                columns,
                public_sources=self.public_sources,
            )
            for row in rows:
                values = tuple(row.split("\t"))
                morph = values[0]
                stat = stats[morph]
                sample_examples = _format_examples(
                    [
                        example
                        for example in stat.examples
                        if example[4] & self.public_sources
                    ]
                )
                table.write(
                    values,
                    sampled=in_canary_sample(morph, modulus),
                    sources=stat.sources,
                    sample_values=(*values[:-1], sample_examples),
                )
        return table.summary(path.parent)

    def _write_prefixes(
        self,
        output_dir: Path,
        role_sets: dict[str, set[str]],
    ) -> dict[str, object]:
        rows = []
        for morph, st in sorted(self.prefixes.items()):
            kind = (
                "both"
                if st.kinds == {"derivational", "inflectional"}
                else ",".join(sorted(st.kinds))
            )
            src_pos, tgt_pos = self._deriv_pos_counts(st.deriv_lemmas)
            rows.append(
                "\t".join(
                    (
                        morph,
                        kind,
                        str(st.total_words),
                        str(len(st.lemmas)),
                        str(len(st.deriv_lemmas)),
                        str(st.infl_words),
                        str(st.propagated_words),
                        str(st.adverb_words),
                        str(st.compound_words),
                        str(len(st.next_morphs)),
                        src_pos,
                        tgt_pos,
                        *st.usage_columns(),
                        "1" if morph in self.base_lemmas else "0",
                        _other_roles(morph, "prefix", role_sets),
                        _format_examples(st.examples),
                    )
                )
            )
        return self._write_role_table(
            output_dir / "prefixes.tsv",
            PREFIX_COLUMNS,
            rows,
            self.prefixes,
        )

    def _write_suffixes(
        self,
        output_dir: Path,
        role_sets: dict[str, set[str]],
    ) -> dict[str, object]:
        rows = []
        for morph, st in sorted(self.suffixes.items()):
            src_pos, tgt_pos = self._deriv_pos_counts(st.deriv_lemmas)
            canon = (
                ",".join(sorted(st.canonical_forms))
                if st.canonical_forms
                else EMPTY_CELL
            )
            rows.append(
                "\t".join(
                    (
                        morph,
                        ",".join(sorted(st.kinds)),
                        canon,
                        str(st.total_words),
                        str(len(st.lemmas)),
                        str(len(st.deriv_lemmas)),
                        str(st.propagated_words),
                        str(st.adverb_words),
                        str(st.compound_words),
                        str(len(st.prev_morphs)),
                        src_pos,
                        tgt_pos,
                        *st.usage_columns(),
                        "1" if morph in self.base_lemmas else "0",
                        _other_roles(morph, "suffix", role_sets),
                        _format_examples(st.examples),
                    )
                )
            )
        return self._write_role_table(
            output_dir / "suffixes.tsv",
            SUFFIX_COLUMNS,
            rows,
            self.suffixes,
        )

    def _write_interfixes(
        self,
        output_dir: Path,
        role_sets: dict[str, set[str]],
    ) -> dict[str, object]:
        rows = [
            "\t".join(
                (
                    morph,
                    str(st.total_words),
                    str(len(st.lemmas)),
                    str(len(st.compound_lemmas)),
                    str(st.propagated_words),
                    str(len(st.left_stems)),
                    str(len(st.right_stems)),
                    *st.usage_columns(),
                    "1" if morph in self.base_lemmas else "0",
                    _other_roles(morph, "interfix", role_sets),
                    _format_examples(st.examples),
                )
            )
            for morph, st in sorted(self.interfixes.items())
        ]
        return self._write_role_table(
            output_dir / "interfixes.tsv",
            INTERFIX_COLUMNS,
            rows,
            self.interfixes,
        )

    def _write_separators(self, output_dir: Path) -> dict[str, object]:
        rows = [
            "\t".join(
                (
                    morph,
                    str(st.total_words),
                    str(len(st.lemmas)),
                    str(len(st.stems)),
                    str(len(st.endings)),
                    *st.usage_columns(),
                    _format_examples(st.examples),
                )
            )
            for morph, st in sorted(self.separators.items())
        ]
        return self._write_role_table(
            output_dir / "separators.tsv",
            SEPARATOR_COLUMNS,
            rows,
            self.separators,
        )

    def _write_clitics(
        self,
        output_dir: Path,
        role_sets: dict[str, set[str]],
    ) -> dict[str, object]:
        rows = [
            "\t".join(
                (
                    morph,
                    str(st.total_words),
                    str(len(st.lemmas)),
                    str(len(st.stems)),
                    str(len(st.endings)),
                    _format_counter(st.gram_classes),
                    *st.usage_columns(),
                    "1" if morph in self.base_lemmas else "0",
                    _other_roles(morph, "clitic", role_sets),
                    _format_examples(st.examples),
                )
            )
            for morph, st in sorted(self.clitics.items())
        ]
        return self._write_role_table(
            output_dir / "clitics.tsv",
            CLITIC_COLUMNS,
            rows,
            self.clitics,
        )

    def _write_endings(
        self,
        output_dir: Path,
        role_sets: dict[str, set[str]],
    ) -> dict[str, object]:
        rows = []
        for morph, st in sorted(self.endings.items()):
            other = (
                EMPTY_CELL
                if morph == ZERO_ENDING
                else _other_roles(morph, "ending", role_sets)
            )
            is_lemma = (
                "0"
                if morph == ZERO_ENDING
                else ("1" if morph in self.base_lemmas else "0")
            )
            rows.append(
                "\t".join(
                    (
                        morph,
                        str(st.total_words),
                        str(st.citation_words),
                        str(st.inflected_words),
                        str(len(st.lemmas)),
                        str(len(st.stems)),
                        str(st.prefixed_words),
                        _format_counter(st.gram_classes),
                        *st.usage_columns(),
                        is_lemma,
                        other,
                        _format_examples(st.examples),
                    )
                )
            )
        return self._write_role_table(
            output_dir / "endings.tsv",
            ENDING_COLUMNS,
            rows,
            self.endings,
        )

    def _write_stems(
        self,
        output_dir: Path,
        role_sets: dict[str, set[str]],
        sample_modulus: int,
    ) -> dict[str, object]:
        rows = (
            "\t".join(
                (
                    morph,
                    str(st.total_words),
                    str(len(st.lemmas)),
                    str(st.infl_words),
                    str(st.deriv_only_words),
                    str(st.compound_left_words),
                    str(st.compound_right_words),
                    str(st.adverb_words),
                    str(st.uninflected_words),
                    str(len(st.prefixes)),
                    str(len(st.suffixes)),
                    str(len(st.endings)),
                    *st.usage_columns(),
                    "1" if morph in self.base_lemmas else "0",
                    _other_roles(morph, "stem", role_sets),
                    _format_examples(st.examples),
                )
            )
            for morph, st in sorted(self.stems.items())
        )
        return self._write_role_table(
            output_dir / STEMS_FILENAME,
            STEM_COLUMNS,
            rows,
            self.stems,
            sample_modulus,
        )

    def _write_morph_roles(
        self,
        output_dir: Path,
        role_sets: dict[str, set[str]],
    ) -> dict[str, object]:
        all_morphs: set[str] = set()
        for morphs in role_sets.values():
            all_morphs.update(morphs)
        rows: list[tuple[str, int]] = []
        role_stats: dict[str, Mapping[str, BaseMorphStats]] = {
            "prefix": self.prefixes,
            "stem": self.stems,
            "interfix": self.interfixes,
            "suffix": self.suffixes,
            "ending": self.endings,
            "clitic": self.clitics,
        }
        for morph in sorted(all_morphs):
            roles = [role for role in ROLE_ORDER if morph in role_sets[role]]
            if len(roles) < MIN_MULTI_ROLES:
                continue
            sources = 0
            for role in roles:
                sources |= role_stats[role][morph].sources
            p_cnt = (
                self.prefixes[morph].total_words
                if morph in self.prefixes
                else 0
            )
            st_cnt = (
                self.stems[morph].total_words if morph in self.stems else 0
            )
            i_cnt = (
                self.interfixes[morph].total_words
                if morph in self.interfixes
                else 0
            )
            sf_cnt = (
                self.suffixes[morph].total_words
                if morph in self.suffixes
                else 0
            )
            e_cnt = (
                self.endings[morph].total_words
                if morph in self.endings and morph != ZERO_ENDING
                else 0
            )
            c_cnt = (
                self.clitics[morph].total_words if morph in self.clitics else 0
            )
            total = p_cnt + st_cnt + i_cnt + sf_cnt + e_cnt + c_cnt
            row = "\t".join(
                (
                    morph,
                    str(len(roles)),
                    ",".join(roles),
                    str(total),
                    str(p_cnt),
                    str(st_cnt),
                    str(i_cnt),
                    str(sf_cnt),
                    str(e_cnt),
                    str(c_cnt),
                    "1" if morph in self.base_lemmas else "0",
                )
            )
            rows.append((row, sources))
        self.multi_role_morphs = len(rows)
        return write_tsv_summary(
            output_dir,
            output_dir / "morph_roles.tsv",
            MORPH_ROLES_COLUMNS,
            rows,
            TsvSampling(self.public_sources),
        )

    def _build_inventory(
        self,
        role_sets: dict[str, set[str]],
    ) -> dict[str, object]:
        prefix_kinds = Counter(
            "both"
            if st.kinds == {"derivational", "inflectional"}
            else ",".join(sorted(st.kinds))
            for st in self.prefixes.values()
        )
        suffix_kinds = Counter(
            ",".join(sorted(st.kinds)) for st in self.suffixes.values()
        )
        all_morphs: set[str] = set()
        for morphs in role_sets.values():
            all_morphs.update(morphs)
        role_counts = Counter(
            sum(1 for role in ROLE_ORDER if morph in role_sets[role])
            for morph in all_morphs
        )
        multi_role = {
            str(count): total
            for count, total in sorted(role_counts.items())
            if count > 1
        }
        return {
            "prefixes": {
                "total": len(self.prefixes),
                "by_kind": dict(sorted(prefix_kinds.items())),
            },
            "suffixes": {
                "total": len(self.suffixes),
                "by_kind": dict(sorted(suffix_kinds.items())),
            },
            "interfixes": {
                "total": len(self.interfixes),
                "morphs": sorted(self.interfixes),
            },
            "separators": {
                "total": len(self.separators),
                "morphs": sorted(self.separators),
            },
            "clitics": {
                "total": len(self.clitics),
                "morphs": sorted(self.clitics),
            },
            "endings": {
                "total": len(self.endings),
                "includes_zero_ending": ZERO_ENDING in self.endings,
            },
            "stems": {
                "total": len(self.stems),
                "stems_that_are_base_lemmas": sum(
                    1 for morph in self.stems if morph in self.base_lemmas
                ),
            },
            "multi_role_morphs": {
                "total": sum(multi_role.values()),
                "by_role_count": multi_role,
            },
        }

    def coverage_summary(self) -> dict[str, object]:
        """Return word coverage and pattern stats for SUMMARY.yaml."""
        top_patterns = dict(self.by_morph_pattern.most_common(TOP_PATTERNS))
        return {
            "base_lemmas": len(self.base_lemmas),
            "supported_word_rows": self.total_rows,
            "supported_unique_words": self.unique_words,
            "dual_analysis_words": self.dual_analysis_words,
            "citation_rows": self.citation_rows,
            "nkjp1m_rows": self.nkjp1m_rows,
            "nkjp1m_freq_total": self.nkjp1m_freq_total,
            "by_analysis_source": dict(
                sorted(self.by_analysis_source.items())
            ),
            "by_morph_count": {
                str(count): total
                for count, total in sorted(self.by_morph_count.items())
            },
            "top_morph_patterns": top_patterns,
        }
