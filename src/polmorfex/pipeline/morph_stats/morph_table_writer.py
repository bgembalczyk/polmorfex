"""The ``MorphTableWriter`` class."""

from collections import Counter
from contextlib import ExitStack
from typing import TYPE_CHECKING

from polmorfex.core.constants import DEFAULT_SAMPLE_MODULUS, EMPTY_CELL
from polmorfex.core.io import (
    SampledTsvWriter,
    TsvSampling,
    sample_path_of,
    write_tsv_summary,
)
from polmorfex.core.morphology import ZERO_ENDING
from polmorfex.core.paths import STEMS_FILENAME
from polmorfex.core.sampling import in_canary_sample
from polmorfex.pipeline.morph_stats.constants import (
    CLITIC_COLUMNS,
    ENDING_COLUMNS,
    INTERFIX_COLUMNS,
    MIN_MULTI_ROLES,
    MORPH_ROLES_COLUMNS,
    PREFIX_COLUMNS,
    ROLE_ORDER,
    SEPARATOR_COLUMNS,
    STEM_COLUMNS,
    SUFFIX_COLUMNS,
)
from polmorfex.pipeline.morph_stats.counters import (
    format_counter,
    format_examples,
)
from polmorfex.pipeline.morph_stats.dataclasses import WrittenMorphTables
from polmorfex.pipeline.morph_stats.functions import other_roles

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence
    from pathlib import Path

    from polmorfex.pipeline.morph_stats.dataclasses import (
        BaseMorphStats,
        DerivPosIndex,
        RoleStats,
    )


class MorphTableWriter:
    """Write the morph inventory tables of the collected stats."""

    def __init__(
        self,
        stats: RoleStats,
        base_lemmas: set[str],
        deriv_pos: DerivPosIndex,
        public_sources: int,
    ) -> None:
        """Bind the stats to write and what the tables look up."""
        self.stats = stats
        self.base_lemmas = base_lemmas
        self.deriv_pos = deriv_pos
        self.public_sources = public_sources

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
        return format_counter(src), format_counter(tgt)

    def write_morph_tables(
        self,
        output_dir: Path,
        stem_sample_modulus: int,
    ) -> WrittenMorphTables:
        """Write all eight morph tables and return summary metadata."""
        role_sets = self.stats.role_sets()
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
        }
        morph_roles, multi_role_morphs = self._write_morph_roles(
            output_dir, role_sets
        )
        tables["morph_roles"] = morph_roles
        return WrittenMorphTables(
            tables,
            self._build_inventory(role_sets),
            multi_role_morphs,
        )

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
                sample_examples = format_examples(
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
        for morph, st in sorted(self.stats.prefixes.items()):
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
                        other_roles(morph, "prefix", role_sets),
                        format_examples(st.examples),
                    )
                )
            )
        return self._write_role_table(
            output_dir / "prefixes.tsv",
            PREFIX_COLUMNS,
            rows,
            self.stats.prefixes,
        )

    def _write_suffixes(
        self,
        output_dir: Path,
        role_sets: dict[str, set[str]],
    ) -> dict[str, object]:
        rows = []
        for morph, st in sorted(self.stats.suffixes.items()):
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
                        other_roles(morph, "suffix", role_sets),
                        format_examples(st.examples),
                    )
                )
            )
        return self._write_role_table(
            output_dir / "suffixes.tsv",
            SUFFIX_COLUMNS,
            rows,
            self.stats.suffixes,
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
                    other_roles(morph, "interfix", role_sets),
                    format_examples(st.examples),
                )
            )
            for morph, st in sorted(self.stats.interfixes.items())
        ]
        return self._write_role_table(
            output_dir / "interfixes.tsv",
            INTERFIX_COLUMNS,
            rows,
            self.stats.interfixes,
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
                    format_examples(st.examples),
                )
            )
            for morph, st in sorted(self.stats.separators.items())
        ]
        return self._write_role_table(
            output_dir / "separators.tsv",
            SEPARATOR_COLUMNS,
            rows,
            self.stats.separators,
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
                    format_counter(st.gram_classes),
                    *st.usage_columns(),
                    "1" if morph in self.base_lemmas else "0",
                    other_roles(morph, "clitic", role_sets),
                    format_examples(st.examples),
                )
            )
            for morph, st in sorted(self.stats.clitics.items())
        ]
        return self._write_role_table(
            output_dir / "clitics.tsv",
            CLITIC_COLUMNS,
            rows,
            self.stats.clitics,
        )

    def _write_endings(
        self,
        output_dir: Path,
        role_sets: dict[str, set[str]],
    ) -> dict[str, object]:
        rows = []
        for morph, st in sorted(self.stats.endings.items()):
            other = (
                EMPTY_CELL
                if morph == ZERO_ENDING
                else other_roles(morph, "ending", role_sets)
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
                        format_counter(st.gram_classes),
                        *st.usage_columns(),
                        is_lemma,
                        other,
                        format_examples(st.examples),
                    )
                )
            )
        return self._write_role_table(
            output_dir / "endings.tsv",
            ENDING_COLUMNS,
            rows,
            self.stats.endings,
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
                    other_roles(morph, "stem", role_sets),
                    format_examples(st.examples),
                )
            )
            for morph, st in sorted(self.stats.stems.items())
        )
        return self._write_role_table(
            output_dir / STEMS_FILENAME,
            STEM_COLUMNS,
            rows,
            self.stats.stems,
            sample_modulus,
        )

    def _write_morph_roles(
        self,
        output_dir: Path,
        role_sets: dict[str, set[str]],
    ) -> tuple[dict[str, object], int]:
        all_morphs: set[str] = set()
        for morphs in role_sets.values():
            all_morphs.update(morphs)
        rows: list[tuple[str, int]] = []
        role_stats = self.stats.by_role()
        for morph in sorted(all_morphs):
            roles = [role for role in ROLE_ORDER if morph in role_sets[role]]
            if len(roles) < MIN_MULTI_ROLES:
                continue
            sources = 0
            for role in roles:
                sources |= role_stats[role][morph].sources
            counts = [
                role_stats[role][morph].total_words
                if morph in role_sets[role]
                else 0
                for role in ROLE_ORDER
            ]
            row = "\t".join(
                (
                    morph,
                    str(len(roles)),
                    ",".join(roles),
                    str(sum(counts)),
                    *map(str, counts),
                    "1" if morph in self.base_lemmas else "0",
                )
            )
            rows.append((row, sources))
        summary = write_tsv_summary(
            output_dir,
            output_dir / "morph_roles.tsv",
            MORPH_ROLES_COLUMNS,
            rows,
            TsvSampling(self.public_sources),
        )
        return summary, len(rows)

    def _build_inventory(
        self,
        role_sets: dict[str, set[str]],
    ) -> dict[str, object]:
        prefix_kinds = Counter(
            "both"
            if st.kinds == {"derivational", "inflectional"}
            else ",".join(sorted(st.kinds))
            for st in self.stats.prefixes.values()
        )
        suffix_kinds = Counter(
            ",".join(sorted(st.kinds)) for st in self.stats.suffixes.values()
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
                "total": len(self.stats.prefixes),
                "by_kind": dict(sorted(prefix_kinds.items())),
            },
            "suffixes": {
                "total": len(self.stats.suffixes),
                "by_kind": dict(sorted(suffix_kinds.items())),
            },
            "interfixes": {
                "total": len(self.stats.interfixes),
                "morphs": sorted(self.stats.interfixes),
            },
            "separators": {
                "total": len(self.stats.separators),
                "morphs": sorted(self.stats.separators),
            },
            "clitics": {
                "total": len(self.stats.clitics),
                "morphs": sorted(self.stats.clitics),
            },
            "endings": {
                "total": len(self.stats.endings),
                "includes_zero_ending": ZERO_ENDING in self.stats.endings,
            },
            "stems": {
                "total": len(self.stats.stems),
                "stems_that_are_base_lemmas": sum(
                    1
                    for morph in self.stats.stems
                    if morph in self.base_lemmas
                ),
            },
            "multi_role_morphs": {
                "total": sum(multi_role.values()),
                "by_role_count": multi_role,
            },
        }
