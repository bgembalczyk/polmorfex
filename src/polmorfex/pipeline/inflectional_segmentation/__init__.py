"""Segment inflections and propagate derivational and compound cuts.

Reads strictly backward from ``02_word_relations/inflections.tsv``,
``02_word_relations/identity_forms.tsv``,
``02_word_relations/{derivations,ambiguous}.tsv``,
``03b_segmentations/{prefix,suffix}_segmentations.tsv`` and
``03c_words/compounds_o.tsv``. Never reads ``deferred/`` or
``linguistic/``.

For each ``base_lemma`` paradigm in ``inflections.tsv``:
- Productive inflectional prefixes (``nie+``, ``naj+``) are discovered
  directly from paradigm pairs ``word == prefix + other_form``.
- Productive agglutinative verb clitics (``+by``, ``+m``, ``+ś``,
  ``+em``, ``+eś``, ``+śmy``, ``+ście``) are discovered directly from
  ``praet``/``cond`` paradigm pairs and peeled off the inflectional
  ending into the ``clitics`` column.
- Active unambiguous proper-name inflections from Stage 02
  ``proper_name_inflections.tsv`` are segmented into
  ``proper_inflection_segmentations.tsv``.
- The consonant-preserving base stem strips trailing Polish vowels
  (and infinitive ``-ć`` on verb paradigms, identified purely by forms
  extending ``lemma[:-1]`` without ``ć -> ci`` palatalization).
- Citation forms from ``identity_forms.tsv`` whose lemma has a paradigm
  in ``inflections.tsv`` are segmented right alongside inflected forms.
- Forms preserving all stem consonants with pure alphabetic endings go
  to ``inflection_segmentations.tsv`` (and, when ``base_lemma`` has
  Stage 03b/03c cuts, to ``propagated_segmentations.tsv``).
- Common uninflected adverbs (``pos`` containing ``R``) from
  ``identity_forms.tsv`` matching a unique ``-y``/``-i`` adjective stem
  with ``-ie``/``-o`` go to ``adverb_segmentations.tsv``; remaining
  common uninflected words go to ``uninflected_words.tsv``.
- Forms with an orthographic separator (hyphen or apostrophe) between
  ``base_lemma`` (or ``stem``) and an alphabetic ending (e.g.
  ``abs-em``, ``dj'ami``) are segmented into
  ``stem + separator + ending`` right inside
  ``inflection_segmentations.tsv``.
- Corpus URI/URL entries (e.g. ``http://...``, ``news:...``) go to
  ``removed/urls.tsv``.
- Remaining forms with non-alphabetic endings (e.g. ``dwu-``,
  ``fajerwerk''``) go to ``deferred/non_alphabetic_endings.tsv``.
- Forms with stem alternations or stems shorter than ``min_stem_length``
  go to ``linguistic/alternations.tsv``.
"""

from polmorfex.pipeline.inflectional_segmentation.build_counters import (
    BuildCounters,
)
from polmorfex.pipeline.inflectional_segmentation.constants import (
    ADV_COLUMNS,
    ALT_COLUMNS,
    DEFAULT_ADVERB_MODULUS,
    DEFAULT_ALTERNATION_MODULUS,
    DEFAULT_MIN_ADVERB_STEM_LENGTH,
    DEFAULT_MIN_PREFIX_LEMMAS,
    DEFAULT_MIN_STEM_LENGTH,
    DEFAULT_NON_ALPHA_MODULUS,
    DEFAULT_PROPAGATED_MODULUS,
    DEFAULT_SEGMENTATION_MODULUS,
    DEFAULT_UNINFLECTED_MODULUS,
    INFL_COLUMNS,
    MAX_CLITIC_LEN,
    MAX_PREFIX_LEN,
    MIN_INFINITIVE_LEN,
    MIN_TAG_PARTS,
    NON_ALPHA_COLUMNS,
    PROP_COLUMNS,
    UNINFLECTED_COLUMNS,
    URL_COLUMNS,
)
from polmorfex.pipeline.inflectional_segmentation.functions import (
    base_stem,
    build_adj_stem_map,
    collect_verb_buckets,
    description,
    discover_clitics,
    discover_paradigm_prefixes,
    find_suffix_step,
    group_paradigms,
    is_url_token,
    is_verb_infinitive_paradigm,
    load_active_deriv_words,
    load_base_cuts,
    load_identity_pos,
    load_tagged_pairs,
    match_clitic,
    match_deadjectival_adverb,
    open_tables,
    peel_clitics,
    process_pair,
    process_uninflected_identities,
    record_clean_counters,
    render_propagated,
    segment_inflections,
    split_inflection,
    split_separated_inflection,
    write_propagated,
)
from polmorfex.pipeline.inflectional_segmentation.options import (
    InflectionalSegmentationOptions,
)
from polmorfex.pipeline.inflectional_segmentation.output_tables import (
    OutputTables,
)
from polmorfex.pipeline.inflectional_segmentation.processing_context import (
    ProcessingContext,
)
from polmorfex.pipeline.inflectional_segmentation.result import (
    InflectionalSegmentationResult,
)
from polmorfex.pipeline.inflectional_segmentation.types import (
    SlotKey,
    VerbBuckets,
)

__all__ = [
    "ADV_COLUMNS",
    "ALT_COLUMNS",
    "DEFAULT_ADVERB_MODULUS",
    "DEFAULT_ALTERNATION_MODULUS",
    "DEFAULT_MIN_ADVERB_STEM_LENGTH",
    "DEFAULT_MIN_PREFIX_LEMMAS",
    "DEFAULT_MIN_STEM_LENGTH",
    "DEFAULT_NON_ALPHA_MODULUS",
    "DEFAULT_PROPAGATED_MODULUS",
    "DEFAULT_SEGMENTATION_MODULUS",
    "DEFAULT_UNINFLECTED_MODULUS",
    "INFL_COLUMNS",
    "MAX_CLITIC_LEN",
    "MAX_PREFIX_LEN",
    "MIN_INFINITIVE_LEN",
    "MIN_TAG_PARTS",
    "NON_ALPHA_COLUMNS",
    "PROP_COLUMNS",
    "UNINFLECTED_COLUMNS",
    "URL_COLUMNS",
    "BuildCounters",
    "InflectionalSegmentationOptions",
    "InflectionalSegmentationResult",
    "OutputTables",
    "ProcessingContext",
    "SlotKey",
    "VerbBuckets",
    "base_stem",
    "build_adj_stem_map",
    "collect_verb_buckets",
    "description",
    "discover_clitics",
    "discover_paradigm_prefixes",
    "find_suffix_step",
    "group_paradigms",
    "is_url_token",
    "is_verb_infinitive_paradigm",
    "load_active_deriv_words",
    "load_base_cuts",
    "load_identity_pos",
    "load_tagged_pairs",
    "match_clitic",
    "match_deadjectival_adverb",
    "open_tables",
    "peel_clitics",
    "process_pair",
    "process_uninflected_identities",
    "record_clean_counters",
    "render_propagated",
    "segment_inflections",
    "split_inflection",
    "split_separated_inflection",
    "write_propagated",
]
