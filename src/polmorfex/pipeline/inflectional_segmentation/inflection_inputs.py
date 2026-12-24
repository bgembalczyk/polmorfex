"""The ``InflectionInputs`` class."""

from collections import defaultdict
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from polmorfex.core.io import manifest_sha256
from polmorfex.core.paths import (
    INFLECTIONS_FILENAME,
    PROPER_NAME_INFLECTIONS_FILENAME,
)

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.core.types import Pair
    from polmorfex.pipeline.inflectional_segmentation.dataclasses import (
        InflectionalSegmentationOptions,
    )
    from polmorfex.pipeline.types import MaskedPair, RichMeta


@dataclass(slots=True)
class InflectionInputs:
    """Inputs loaded from Stage 02 for the segmentation."""

    pairs: list[MaskedPair]
    tags_by_pair: dict[Pair, str]
    proper_pairs: list[MaskedPair]
    paradigms: dict[str, set[str]]
    proper_paradigms: dict[str, set[str]]
    active_words: set[str]
    identity_pos: dict[str, str]
    identity_sources: dict[tuple[str, ...], int]
    citation_pairs: list[MaskedPair]
    proper_citation_pairs: list[MaskedPair]
    pair_meta: dict[Pair, RichMeta] = field(default_factory=dict)
    proper_pair_meta: dict[Pair, RichMeta] = field(default_factory=dict)
    identity_rich: dict[str, RichMeta] = field(default_factory=dict)

    @classmethod
    def load(
        cls,
        opts: InflectionalSegmentationOptions,
    ) -> InflectionInputs:
        """Load the Stage 02 inputs and build the citation pairs."""
        # Local import: functions.py imports InflectionInputs from
        # this module at module level, so a top-level import would
        # be circular.
        from polmorfex.pipeline.inflectional_segmentation.functions import (  # noqa: PLC0415
            group_paradigms,
            load_active_deriv_words,
            load_identity_forms,
            load_tagged_pairs_with_meta,
        )

        relations = opts.word_relations_dir
        loaded = load_tagged_pairs_with_meta(relations / INFLECTIONS_FILENAME)
        pairs = loaded.pairs
        tags_by_pair = loaded.tags
        pair_meta = loaded.meta
        proper = load_tagged_pairs_with_meta(
            relations / PROPER_NAME_INFLECTIONS_FILENAME,
            include_tags=False,
        )
        proper_pairs = proper.pairs
        proper_pair_meta = proper.meta

        paradigms: defaultdict[str, set[str]] = defaultdict(set)
        active_words = load_active_deriv_words(relations)
        for word, lemma, _ in pairs:
            paradigms[lemma].add(word)
            active_words.add(word)
            active_words.add(lemma)
        proper_paradigms = group_paradigms(
            (w, lemma) for w, lemma, _ in proper_pairs
        )

        identity = load_identity_forms(relations)
        citation_pairs = [
            (word, word, identity.sources.get((word,), 0))
            for word in sorted(identity.pos)
            if word in paradigms
        ]
        proper_citation_pairs = [
            (word, word, identity.sources.get((word,), 0))
            for word, pos in sorted(identity.pos.items())
            if pos == "proper"
            and word in proper_paradigms
            and word not in paradigms
        ]
        return cls(
            pairs=pairs,
            tags_by_pair=tags_by_pair,
            proper_pairs=proper_pairs,
            paradigms=paradigms,
            proper_paradigms=proper_paradigms,
            active_words=active_words,
            identity_pos=identity.pos,
            identity_sources=identity.sources,
            citation_pairs=citation_pairs,
            proper_citation_pairs=proper_citation_pairs,
            pair_meta=pair_meta,
            proper_pair_meta=proper_pair_meta,
            identity_rich=identity.rich,
        )

    def upstream_summary(self, infl_path: Path) -> dict[str, object]:
        """Return the ``upstream_stage`` section of the summary."""
        return {
            "stage": "02_word_relations",
            "file": str(infl_path),
            "inflection_rows": len(self.pairs),
            "proper_inflection_rows": len(self.proper_pairs),
            "citation_rows": len(self.citation_pairs),
            "proper_citation_rows": len(self.proper_citation_pairs),
            "sha256": manifest_sha256(infl_path),
        }
