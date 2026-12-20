"""Functions of the ``inflectional_segmentation`` stage."""

import heapq
import time
from collections import Counter, defaultdict
from contextlib import ExitStack
from typing import TYPE_CHECKING, Literal

from polmorfex.core.constants import EMPTY_CELL
from polmorfex.core.io import (
    SampledTsvWriter,
    TsvSampling,
    atomic_stage,
    prepare_output_dir,
    read_columns,
    read_key_value_map,
    read_tsv_header,
    sample_path_of,
    source_columns,
    write_count_table,
    write_summary_yaml,
    write_tsv_summary,
)
from polmorfex.core.morphology import (
    ADVERB_SUFFIXES,
    ORTHO_SEPARATORS,
    POLISH_VOWELS,
    cut_positions,
    join_morphs,
    render_cuts,
)
from polmorfex.core.paths import (
    ADVERB_SEGMENTATIONS_FILENAME,
    COMPOUNDS_O_FILENAME,
    DERIV_RELATION_FILES,
    DERIV_SEGMENTATION_FILES,
    IDENTITY_FORMS_FILENAME,
    INFLECTION_SEGMENTATIONS_FILENAME,
    INFLECTIONAL_SEG_DIRNAME,
    INFLECTIONS_FILENAME,
    PREFIX_SEGMENTATIONS_FILENAME,
    PREFIX_SUFFIX_SEGMENTATIONS_FILENAME,
    PREFIXES_FILENAME,
    PROPAGATED_SEGMENTATIONS_FILENAME,
    PROPER_INFLECTION_SEGMENTATIONS_FILENAME,
    PROPER_NAME_INFLECTIONS_FILENAME,
    STEMS_FILENAME,
    SUFFIX_SEGMENTATIONS_FILENAME,
    TYPED_SEGMENTS_FILENAME,
    UNINFLECTED_WORDS_FILENAME,
)
from polmorfex.core.sampling import in_canary_sample
from polmorfex.core.source_flags import (
    INFLECTION_SOURCES,
    format_sources,
    mask_from_csv,
    mask_from_flags,
    public_source_mask,
)
from polmorfex.pipeline.morph_stats import (
    DerivationalSplits,
    MorphPiece,
    TypedSpan,
    build_lemma_spans,
    clip_spans,
)
from polmorfex.pipeline.typed_segments import (
    TypedSegmentRow,
    TypedSegmentsWriter,
)
from polmorfex.sources import compute_sha256

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence
    from pathlib import Path

    from polmorfex.pipeline.types import (
        SlotKey,
        VerbBuckets,
    )
from polmorfex.pipeline.inflectional_segmentation.constants import (
    ADV_COLUMNS,
    ALT_COLUMNS,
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
from polmorfex.pipeline.inflectional_segmentation.dataclasses import (
    BuildCounters,
    IdentityClassification,
    InflectionalSegmentationOptions,
    InflectionalSegmentationResult,
    InflectionInputs,
    InflectionRules,
    OutputTables,
    PairClassification,
    ProcessingContext,
)


def load_base_cuts(
    derivations_seg_dir: Path,
    compounds_dir: Path,
) -> dict[str, set[int]]:
    """Combine morpheme boundaries of derivations and compounds."""
    cuts_by_word: defaultdict[str, set[int]] = defaultdict(set)
    for filename in DERIV_SEGMENTATION_FILES:
        path = derivations_seg_dir / filename
        if not path.is_file():
            continue
        for word, morphs in read_columns(path, ("word", "morphs")):
            cuts_by_word[word].update(cut_positions(morphs))

    compounds_path = compounds_dir / COMPOUNDS_O_FILENAME
    if compounds_path.is_file():
        for word, before, chain, after in read_columns(
            compounds_path, ("word", "before", "chain", "after")
        ):
            morphs = join_morphs((before, chain, after))
            cuts_by_word[word].update(cut_positions(morphs))
    return dict(cuts_by_word)


def load_identity_forms(
    word_relations_dir: Path,
) -> tuple[
    dict[str, str],
    dict[tuple[str, ...], int],
    dict[str, tuple[int, str]],
]:
    """Load POS, source masks, and rich meta of identity forms once."""
    path = word_relations_dir / IDENTITY_FORMS_FILENAME
    if not path.is_file():
        return {}, {}, {}
    header = read_tsv_header(path)
    header_set = set(header)
    has_rich = {"nkjp1m_freq", "tags"} <= header_set
    csv_cols, flag_cols = source_columns(header)
    rich_cols = ("nkjp1m_freq", "tags") if has_rich else ()
    columns = (
        "word",
        "pos",
        *rich_cols,
        *(header[i] for i in csv_cols),
        *(header[i] for i, _ in flag_cols),
    )
    identity_pos: dict[str, str] = {}
    identity_sources: dict[tuple[str, ...], int] = {}
    identity_rich: dict[str, tuple[int, str]] = {}
    rich_offset = len(rich_cols)
    csv_end = rich_offset + len(csv_cols)
    for word, pos, *values in read_columns(path, columns):
        identity_pos[word] = pos
        if has_rich:
            freq = int(values[0]) if values[0] else 0
            raw_tags = values[1]
            tags = "" if not raw_tags or raw_tags == EMPTY_CELL else raw_tags
            if freq or tags:
                identity_rich[word] = (freq, tags)
        if csv_cols or flag_cols:
            key = (word,)
            mask = identity_sources.get(key, 0)
            for value in values[rich_offset:csv_end]:
                mask |= mask_from_csv(value)
            for (_, bit), value in zip(
                flag_cols, values[csv_end:], strict=True
            ):
                if value == "1":
                    mask |= bit
            identity_sources[key] = mask
    return identity_pos, identity_sources, identity_rich


def load_identity_pos(word_relations_dir: Path) -> dict[str, str]:
    """Map the identity forms to their part of speech."""
    path = word_relations_dir / IDENTITY_FORMS_FILENAME
    if not path.is_file():
        return {}
    return read_key_value_map(path, "word", "pos")


def load_active_deriv_words(word_relations_dir: Path) -> set[str]:
    """Collect the words of the derivation relations."""
    words: set[str] = set()
    for filename in DERIV_RELATION_FILES:
        path = word_relations_dir / filename
        if not path.is_file():
            continue
        for word, lemma in read_columns(path, ("word", "base_lemma")):
            words.add(word)
            words.add(lemma)
    return words


def load_tagged_pairs_with_meta(
    path: Path,
    *,
    include_tags: bool = True,
) -> tuple[
    list[tuple[str, str, int]],
    dict[tuple[str, str], str],
    dict[tuple[str, str], tuple[int, str]],
]:
    """Load inflection pairs with sources, tags, and frequency meta."""
    if not path.is_file():
        return [], {}, {}
    header = read_tsv_header(path)
    header_set = set(header)
    sources = tuple(
        source for source in INFLECTION_SOURCES if source.column in header
    )
    flags = tuple(source.column for source in sources)
    has_freq = "nkjp1m_freq" in header_set
    has_tags = "tags" in header_set
    extra: list[str] = []
    if has_tags:
        extra.append("tags")
    if has_freq:
        extra.append("nkjp1m_freq")
    columns = ("word", "base_lemma", *extra, *flags)
    pairs: list[tuple[str, str, int]] = []
    tags_by_pair: dict[tuple[str, str], str] = {}
    pair_meta: dict[tuple[str, str], tuple[int, str]] = {}
    flag_offset = len(extra)
    for word, lemma, *tail in read_columns(path, columns):
        mask = mask_from_flags(tail[flag_offset:], sources)
        pairs.append((word, lemma, mask))
        raw_tag = tail[0] if has_tags else ""
        tag = "" if not raw_tag or raw_tag == EMPTY_CELL else raw_tag
        freq_idx = 1 if has_tags else 0
        freq = int(tail[freq_idx]) if has_freq and tail[freq_idx] else 0
        if include_tags and tag:
            tags_by_pair[word, lemma] = tag
        if freq or tag:
            pair_meta[word, lemma] = (freq, tag)
    return pairs, tags_by_pair, pair_meta


def load_tagged_pairs(
    path: Path,
    *,
    include_tags: bool = True,
) -> tuple[list[tuple[str, str, int]], dict[tuple[str, str], str]]:
    """Load inflection pairs with their sources and optional tags."""
    pairs, tags_by_pair, _ = load_tagged_pairs_with_meta(
        path, include_tags=include_tags
    )
    return pairs, tags_by_pair


def collect_verb_buckets(
    tags_by_pair: dict[tuple[str, str], str],
) -> VerbBuckets:
    """Group ``praet`` and ``cond`` forms by person, number, gender."""
    buckets: defaultdict[str, defaultdict[SlotKey, set[str]]] = defaultdict(
        lambda: defaultdict(set)
    )
    for (word, lemma), tag_str in tags_by_pair.items():
        for tag in tag_str.split("|"):
            parts = tag.split(":")
            if len(parts) < MIN_TAG_PARTS or parts[0] not in {
                "praet",
                "cond",
            }:
                continue
            head, num, gen = parts[0], parts[1], parts[2]
            person = "pri_sec" if ("pri" in parts or "sec" in parts) else "ter"
            buckets[lemma][(head, person, num, gen)].add(word)
    return {
        lemma: dict(lemma_buckets) for lemma, lemma_buckets in buckets.items()
    }


def find_suffix_step(
    forms: set[str],
    base_forms: set[str],
) -> set[str]:
    """Return the endings that turn a base form into another form."""
    found: set[str] = set()
    for word in forms:
        for length in range(1, MAX_CLITIC_LEN + 1):
            if len(word) > length + 1 and word[:-length] in base_forms:
                found.add(word[-length:])
                break
    return found


def discover_clitics(
    verb_buckets: VerbBuckets,
    min_lemmas: int,
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Discover conditional and personal verb clitics from paradigms."""
    cond_lemmas: Counter[str] = Counter()
    person_lemmas: Counter[str] = Counter()

    for buckets in verb_buckets.values():
        slots = {(num, gen) for _, _, num, gen in buckets}
        cond_found: set[str] = set()
        person_found: set[str] = set()
        for num, gen in slots:
            p_ter = buckets.get(("praet", "ter", num, gen), set())
            c_ter = buckets.get(("cond", "ter", num, gen), set())
            cond_found |= find_suffix_step(c_ter, p_ter)
            person_found |= find_suffix_step(
                buckets.get(("cond", "pri_sec", num, gen), set()), c_ter
            )
            person_found |= find_suffix_step(
                buckets.get(("praet", "pri_sec", num, gen), set()), p_ter
            )
        for clitic in cond_found:
            cond_lemmas[clitic] += 1
        for clitic in person_found:
            person_lemmas[clitic] += 1

    cond = tuple(
        sorted(
            (c for c, cnt in cond_lemmas.items() if cnt >= min_lemmas),
            key=lambda item: (-len(item), item),
        )
    )
    person = tuple(
        sorted(
            (c for c, cnt in person_lemmas.items() if cnt >= min_lemmas),
            key=lambda item: (-len(item), item),
        )
    )
    return cond, person


def match_clitic(
    word: str,
    ending: str,
    clitics: tuple[str, ...],
    base_forms: set[str],
) -> str | None:
    """Return the clitic that ends ``word`` after a known base form."""
    for clitic in clitics:
        if (
            len(ending) > len(clitic)
            and ending.endswith(clitic)
            and word[: -len(clitic)] in base_forms
        ):
            return clitic
    for clitic in clitics:
        if len(ending) > len(clitic) and ending.endswith(clitic):
            return clitic
    return None


def peel_clitics(
    word: str,
    ending: str,
    buckets: dict[SlotKey, set[str]] | None,
    cond_clitics: tuple[str, ...],
    person_clitics: tuple[str, ...],
) -> tuple[str, tuple[str, ...]]:
    """Peel discovered personal and conditional clitics off ending."""
    if not ending or not buckets:
        return ending, ()
    word_slots = [key for key, forms in buckets.items() if word in forms]
    if not word_slots:
        return ending, ()

    cur_word = word
    cur_ending = ending
    peeled: list[str] = []

    pri_sec_slots = [key for key in word_slots if key[1] == "pri_sec"]
    if pri_sec_slots:
        bases: set[str] = set()
        for head, _, num, gen in pri_sec_slots:
            bases.update(buckets.get((head, "ter", num, gen), ()))
        matched = match_clitic(cur_word, cur_ending, person_clitics, bases)
        if matched is not None:
            peeled.append(matched)
            cur_word = cur_word[: -len(matched)]
            cur_ending = cur_ending[: -len(matched)]

    cond_slots = [key for key in word_slots if key[0] == "cond"]
    if cond_slots:
        bases = set()
        for _, _, num, gen in cond_slots:
            bases.update(buckets.get(("praet", "ter", num, gen), ()))
        matched = match_clitic(cur_word, cur_ending, cond_clitics, bases)
        if matched is not None:
            peeled.append(matched)
            cur_ending = cur_ending[: -len(matched)]

    peeled.reverse()
    return cur_ending, tuple(peeled)


def discover_paradigm_prefixes(
    paradigms: dict[str, set[str]],
    min_lemmas: int,
) -> tuple[str, ...]:
    """Find productive inflectional prefixes shared across paradigms."""
    prefix_lemmas: defaultdict[str, set[str]] = defaultdict(set)
    for lemma, forms in paradigms.items():
        all_forms = forms | {lemma}
        for word in forms:
            if word[0] == lemma[0]:
                continue
            for length in range(1, MAX_PREFIX_LEN + 1):
                if len(word) > length + 1 and word[length:] in all_forms:
                    prefix_lemmas[word[:length]].add(lemma)
                    break
    productive = [
        prefix
        for prefix, lemmas in prefix_lemmas.items()
        if len(lemmas) >= min_lemmas
    ]
    productive.sort(key=lambda item: (-len(item), item))
    return tuple(productive)


def is_verb_infinitive_paradigm(lemma: str, forms: set[str]) -> bool:
    """Return True if ``lemma`` ending in ``ć`` is an infinitive."""
    if not lemma.endswith("ć") or len(lemma) < MIN_INFINITIVE_LEN:
        return False
    stem_before_c = lemma[:-1]
    cut_index = len(stem_before_c)
    return any(
        word.startswith(stem_before_c)
        and len(word) >= len(lemma)
        and word[cut_index] not in {"c", "ć"}
        for word in forms
    )


def base_stem(lemma: str, forms: set[str]) -> str:
    """Compute the consonant-preserving stem of ``lemma``."""
    stem = lemma[:-1] if is_verb_infinitive_paradigm(lemma, forms) else lemma
    while len(stem) > 1 and stem[-1] in POLISH_VOWELS:
        stem = stem[:-1]
    return stem


def is_url_token(word: str, ending: str) -> bool:
    """Return True if ``word`` is a corpus URI/URL artifact."""
    return "://" in word or (ending.startswith(":") and "." in ending)


def split_separated_inflection(
    word: str,
    lemma: str,
    prefix: str,
    stem: str,
    ending: str,
) -> tuple[str, str, str] | None:
    """Split ``(stem, sep, ending)`` around a hyphen or apostrophe."""
    body = word[len(prefix) :]
    for sep in ORTHO_SEPARATORS:
        if body.startswith(lemma + sep):
            tail = body[len(lemma) + 1 :]
            if tail and tail.isalpha():
                return lemma, sep, tail
    if len(ending) > 1 and ending[0] in ORTHO_SEPARATORS:
        tail = ending[1:]
        if tail.isalpha():
            return stem, ending[0], tail
    return None


def split_inflection(
    word: str,
    lemma: str,
    stem: str,
    prefixes: tuple[str, ...],
) -> tuple[str, str] | None:
    """Split ``word`` into ``(prefix, ending)`` around ``stem``."""
    if word.startswith(stem):
        return "", word[len(stem) :]
    for prefix in prefixes:
        if (
            word.startswith(prefix)
            and not lemma.startswith(prefix)
            and word[len(prefix) :].startswith(stem)
        ):
            return prefix, word[len(prefix) + len(stem) :]
    return None


def build_adj_stem_map(
    stems_by_lemma: dict[str, str],
    identity_pos: dict[str, str],
) -> dict[str, str]:
    """Map clean stems to their unique SGJP/PoliMorf adjective lemma."""
    by_stem: defaultdict[str, set[str]] = defaultdict(set)
    for lemma, stem in stems_by_lemma.items():
        poses = identity_pos.get(lemma, "").split(",")
        if "J" in poses and lemma in {f"{stem}y", f"{stem}i"}:
            by_stem[stem].add(lemma)
    return {
        stem: next(iter(lemmas))
        for stem, lemmas in by_stem.items()
        if len(lemmas) == 1
    }


def match_deadjectival_adverb(
    word: str,
    adj_by_stem: dict[str, str],
    prefixes: tuple[str, ...],
    min_stem_length: int,
) -> tuple[str, str, str, str] | None:
    """Match an uninflected adverb to ``(adj, pref, stem, suf)``."""
    candidates: list[tuple[str, str]] = [("", word)]
    candidates.extend(
        (prefix, word[len(prefix) :])
        for prefix in prefixes
        if word.startswith(prefix) and len(word) > len(prefix) + 2
    )
    for prefix, rest in candidates:
        for suffix in ADVERB_SUFFIXES:
            if not rest.endswith(suffix):
                continue
            stem = rest.removesuffix(suffix)
            if len(stem) < min_stem_length:
                continue
            base_adj = adj_by_stem.get(stem)
            if base_adj is not None:
                return base_adj, prefix, stem, suffix
    return None


def render_propagated(
    word: str,
    parts: tuple[str, str, str, str, tuple[str, ...]],
    lemma_cuts: set[int] | None,
) -> str:
    """Render the propagated segmentation row of a word."""
    prefix, stem, separator, ending, clitics = parts
    offset = len(prefix)
    combined_cuts = (
        {offset + cut for cut in lemma_cuts if 0 < cut < len(stem)}
        if lemma_cuts
        else set()
    )
    cursor = offset
    if prefix:
        combined_cuts.add(cursor)
    cursor += len(stem)
    if separator:
        combined_cuts.add(cursor)
        cursor += len(separator)
        combined_cuts.add(cursor)
    elif ending or clitics:
        combined_cuts.add(cursor)
    cursor += len(ending)
    for clitic in clitics:
        combined_cuts.add(cursor)
        cursor += len(clitic)
    return render_cuts(word, combined_cuts)


def write_propagated(
    pair: tuple[str, str],
    parts: tuple[str, str, str, str, tuple[str, ...]],
    sources: int,
    ctx: ProcessingContext,
) -> None:
    """Write the row of ``pair`` with the cuts of its lemma."""
    word, lemma = pair
    lemma_cuts = ctx.base_cuts.get(lemma)
    if not lemma_cuts:
        return
    ctx.tables.propagated.write(
        (
            word,
            lemma,
            render_cuts(lemma, lemma_cuts),
            render_propagated(word, parts, lemma_cuts),
        ),
        sources=sources,
        sampled=in_canary_sample(word, ctx.opts.propagated_sample_modulus),
    )


def record_clean_counters(
    pair: tuple[str, str],
    parts: tuple[str, str, str, str, tuple[str, ...]],
    counters: BuildCounters,
    sources: int,
) -> None:
    """Count the parts of a cleanly segmented pair."""
    word, lemma = pair
    prefix, stem, separator, ending, clitics = parts
    if word == lemma:
        counters.citation += 1
    if prefix:
        counters.prefixed += 1
        counters.record_morph("prefixes", prefix, sources)
    if separator:
        counters.separated += 1
        counters.separators[separator] += 1
    if clitics:
        counters.clitic_rows += 1
        for clitic in clitics:
            counters.record_morph("clitics", clitic, sources)
    if not ending:
        counters.zero_ending += 1
    counters.record_morph("stems", stem, sources)
    counters.record_morph("endings", ending, sources)


def classify_propagated_source(
    clipped: list[MorphPiece],
    lemma: str,
    compounds: set[str],
) -> str:
    """Return the analysis source label of a propagated stem split."""
    if len(clipped) <= 1:
        return "03d_inflection"
    if lemma in compounds and any(
        piece.role == "interfix" for piece in clipped
    ):
        return "03d_propagated_compound"
    has_prefix = any(piece.role == "prefix" for piece in clipped)
    has_suffix = any(piece.role == "suffix" for piece in clipped)
    if has_prefix and has_suffix:
        return "03d_propagated_prefix_suffix"
    if has_prefix:
        return "03d_propagated_prefix"
    return "03d_propagated_suffix"


def build_inflection_typed_row(
    pair: tuple[str, str],
    all_parts: tuple[str, str, str, str, tuple[str, ...]],
    sources: int,
    ctx: ProcessingContext,
    *,
    is_proper: bool,
) -> TypedSegmentRow:
    """Build a typed segment row passed from Stage 03d to Stage 04."""
    word, lemma = pair
    prefix, stem, separator, ending, clitics = all_parts
    pieces: list[MorphPiece] = []
    if prefix:
        pieces.append(
            MorphPiece(morph=prefix, role="prefix", origin="inflectional")
        )
    if is_proper:
        pieces.append(MorphPiece(morph=stem, role="stem"))
        analysis_source = "03d_proper_inflection"
    else:
        spans = ctx.lemma_spans.get(lemma)
        if spans is not None:
            clipped = clip_spans(stem, spans, propagated=True)
            analysis_source = classify_propagated_source(
                clipped, lemma, ctx.compounds
            )
            pieces.extend(clipped)
        else:
            pieces.append(MorphPiece(morph=stem, role="stem"))
            analysis_source = "03d_inflection"
    if separator:
        pieces.append(MorphPiece(morph=separator, role="separator"))
    if ending:
        pieces.append(MorphPiece(morph=ending, role="ending"))
    if clitics:
        pieces.extend(MorphPiece(morph=c, role="clitic") for c in clitics)
    is_citation = word == lemma
    freq, tags = (
        ctx.identity_rich.get(word, (0, ""))
        if is_citation
        else ctx.pair_meta.get(pair, (0, ""))
    )
    pos = "proper" if is_proper else ctx.identity_pos.get(lemma, "")
    return TypedSegmentRow(
        word=word,
        base_lemma=lemma,
        analysis_source=analysis_source,
        is_citation=is_citation,
        proper=is_proper,
        pos=pos,
        source_mask=sources,
        nkjp1m_freq=freq,
        tags=tags,
        zero_ending=not ending,
        has_infl_prefix=bool(prefix),
        segments=tuple(pieces),
    )


def record_segmentation(
    pair: tuple[str, str],
    all_parts: tuple[str, str, str, str, tuple[str, ...]],
    sources: int,
    ctx: ProcessingContext,
    is_proper: Literal[True, False],
) -> None:
    """Record a segmented pair to the appropriate table and counters."""
    word, lemma = pair
    prefix, stem, separator, ending, clitics = all_parts
    morphs = join_morphs((prefix, stem, separator, ending, *clitics))
    target_table = (
        ctx.tables.proper_segmentations
        if is_proper
        else ctx.tables.segmentations
    )
    modulus = (
        ctx.opts.proper_sample_modulus
        if is_proper
        else ctx.opts.segmentation_sample_modulus
    )
    target_table.write(
        (
            word,
            lemma,
            prefix,
            stem,
            separator,
            ending,
            join_morphs(clitics),
            morphs,
        ),
        sampled=in_canary_sample(word, modulus),
        sources=sources,
    )
    record_clean_counters(pair, all_parts, ctx.counters, sources)
    if not is_proper:
        write_propagated(pair, all_parts, sources, ctx)
    if ctx.tables.typed_segments is not None:
        ctx.tables.typed_segments.write(
            build_inflection_typed_row(
                pair, all_parts, sources, ctx, is_proper=bool(is_proper)
            )
        )


def classify_pair(
    pair: tuple[str, str],
    rules: InflectionRules,
    *,
    min_stem_length: int,
    is_proper: bool = False,
) -> PairClassification:
    """Classify one ``(word, lemma)`` pair without performing I/O."""
    word, lemma = pair
    stem = rules.stems_by_lemma[lemma]
    if len(stem) < min_stem_length:
        return PairClassification(kind="short_stem", stem=stem)

    split = split_inflection(word, lemma, stem, rules.prefixes)
    if split is None:
        return PairClassification(kind="stem_alternation", stem=stem)

    prefix, ending = split
    separator = ""
    if ending and not ending.isalpha():
        if is_url_token(word, ending):
            return PairClassification(
                kind="url", prefix=prefix, stem=stem, ending=ending
            )
        sep_split = split_separated_inflection(
            word, lemma, prefix, stem, ending
        )
        if sep_split is None:
            return PairClassification(
                kind="non_alpha", prefix=prefix, stem=stem, ending=ending
            )
        stem, separator, ending = sep_split

    clitics: tuple[str, ...] = ()
    if not is_proper and not separator and ending:
        ending, clitics = peel_clitics(
            word,
            ending,
            rules.verb_buckets.get(lemma),
            rules.cond_clitics,
            rules.person_clitics,
        )

    return PairClassification(
        kind="segmented",
        prefix=prefix,
        stem=stem,
        separator=separator,
        ending=ending,
        clitics=clitics,
    )


def classify_identity(
    word: str,
    pos: str,
    adj_by_stem: dict[str, str],
    rules: InflectionRules,
    *,
    min_adverb_stem_length: int,
) -> IdentityClassification:
    """Classify an uninflected identity form without performing I/O."""
    poses = pos.split(",")
    if "R" in poses:
        match = match_deadjectival_adverb(
            word,
            adj_by_stem,
            rules.prefixes,
            min_adverb_stem_length,
        )
        if match is not None:
            base_adj, prefix, stem, suffix = match
            propagated = render_propagated(
                word,
                (prefix, stem, "", suffix, ()),
                rules.base_cuts.get(base_adj),
            )
            return IdentityClassification(
                kind="adverb",
                base_adj=base_adj,
                prefix=prefix,
                stem=stem,
                suffix=suffix,
                propagated=propagated,
                pos=pos,
            )
    return IdentityClassification(kind="uninflected", pos=pos or EMPTY_CELL)


def rules_from_context(ctx: ProcessingContext) -> InflectionRules:
    """Extract the pure ``InflectionRules`` from a context."""
    return InflectionRules(
        stems_by_lemma=ctx.stems_by_lemma,
        prefixes=ctx.prefixes,
        cond_clitics=ctx.cond_clitics,
        person_clitics=ctx.person_clitics,
        verb_buckets=ctx.verb_buckets,
        base_cuts=ctx.base_cuts,
    )


def process_pair(
    pair: tuple[str, str],
    sources: int,
    ctx: ProcessingContext,
    *,
    is_proper: bool = False,
    rules: InflectionRules | None = None,
) -> None:
    """Segment one word-lemma pair and write its rows."""
    word, lemma = pair
    opts = ctx.opts
    decision = classify_pair(
        pair,
        rules_from_context(ctx) if rules is None else rules,
        min_stem_length=opts.min_stem_length,
        is_proper=is_proper,
    )
    if decision.kind in {"short_stem", "stem_alternation"}:
        ctx.counters.linguistic[decision.kind] += 1
        ctx.tables.alternations.write(
            (word, lemma, decision.stem, decision.kind),
            sources=sources,
            sampled=in_canary_sample(word, opts.alternation_sample_modulus),
        )
        return
    if decision.kind == "url":
        ctx.counters.removed_urls.append(
            f"{word}\t{lemma}\t{format_sources(sources)}"
        )
        return
    if decision.kind == "non_alpha":
        ctx.tables.non_alpha.write(
            (word, lemma, decision.prefix, decision.stem, decision.ending),
            sources=sources,
            sampled=in_canary_sample(word, opts.non_alpha_sample_modulus),
        )
        return

    all_parts = (
        decision.prefix,
        decision.stem,
        decision.separator,
        decision.ending,
        decision.clitics,
    )
    record_segmentation(pair, all_parts, sources, ctx, is_proper)


def process_uninflected_identities(
    identities: dict[str, str],
    identity_sources: dict[tuple[str, ...], int],
    active_words: set[str],
    adj_by_stem: dict[str, str],
    ctx: ProcessingContext,
) -> None:
    """Write the identity forms that never inflect."""
    opts = ctx.opts
    rules = rules_from_context(ctx)
    for word, pos in sorted(identities.items()):
        if word in active_words or pos == "proper":
            continue
        sources = identity_sources.get((word,), 0)
        decision = classify_identity(
            word,
            pos,
            adj_by_stem,
            rules,
            min_adverb_stem_length=opts.min_adverb_stem_length,
        )
        if decision.kind == "adverb":
            morphs = join_morphs(
                (decision.prefix, decision.stem, decision.suffix)
            )
            ctx.tables.adverbs.write(
                (
                    word,
                    decision.base_adj,
                    decision.prefix,
                    decision.stem,
                    decision.suffix,
                    morphs,
                    decision.propagated,
                ),
                sources=sources,
                sampled=in_canary_sample(word, opts.adverb_sample_modulus),
            )
            if ctx.tables.typed_segments is not None:
                adv_pieces: list[MorphPiece] = []
                if decision.prefix:
                    adv_pieces.append(
                        MorphPiece(
                            morph=decision.prefix,
                            role="prefix",
                            origin="inflectional",
                        )
                    )
                spans = ctx.lemma_spans.get(decision.base_adj)
                if spans is not None:
                    clipped = clip_spans(decision.stem, spans, propagated=True)
                    adv_source = (
                        "03d_adverb_propagated"
                        if len(clipped) > 1
                        else "03d_adverb"
                    )
                    adv_pieces.extend(clipped)
                else:
                    adv_pieces.append(
                        MorphPiece(morph=decision.stem, role="stem")
                    )
                    adv_source = "03d_adverb"
                adv_pieces.append(
                    MorphPiece(
                        morph=decision.suffix,
                        role="suffix",
                        origin="adverbial",
                        canonical=decision.suffix,
                    )
                )
                freq, tags = ctx.identity_rich.get(word, (0, ""))
                ctx.tables.typed_segments.write(
                    TypedSegmentRow(
                        word=word,
                        base_lemma=decision.base_adj,
                        analysis_source=adv_source,
                        is_citation=False,
                        proper=False,
                        pos=pos or "R",
                        source_mask=sources,
                        nkjp1m_freq=freq,
                        tags=tags,
                        zero_ending=False,
                        has_infl_prefix=bool(decision.prefix),
                        segments=tuple(adv_pieces),
                    )
                )
            continue
        ctx.tables.uninflected.write(
            (word, decision.pos),
            sources=sources,
            sampled=in_canary_sample(word, opts.uninflected_sample_modulus),
        )
        if ctx.tables.typed_segments is not None:
            freq, tags = ctx.identity_rich.get(word, (0, ""))
            ctx.tables.typed_segments.write(
                TypedSegmentRow(
                    word=word,
                    base_lemma=word,
                    analysis_source="03d_uninflected",
                    is_citation=True,
                    proper=False,
                    pos="" if decision.pos == EMPTY_CELL else decision.pos,
                    source_mask=sources,
                    nkjp1m_freq=freq,
                    tags=tags,
                    zero_ending=False,
                    has_infl_prefix=False,
                    segments=(MorphPiece(morph=word, role="stem"),),
                )
            )


def load_lemma_spans(
    derivations_seg_dir: Path,
    compounds_dir: Path,
) -> tuple[dict[str, tuple[TypedSpan, ...]], set[str]]:
    """Load Stage 03b/03c typed lemma spans and compound words."""
    prefix = (
        read_key_value_map(
            derivations_seg_dir / PREFIX_SEGMENTATIONS_FILENAME,
            "word",
            "morphs",
        )
        if (derivations_seg_dir / PREFIX_SEGMENTATIONS_FILENAME).is_file()
        else {}
    )
    suffix = (
        read_key_value_map(
            derivations_seg_dir / SUFFIX_SEGMENTATIONS_FILENAME,
            "word",
            "morphs",
        )
        if (derivations_seg_dir / SUFFIX_SEGMENTATIONS_FILENAME).is_file()
        else {}
    )
    prefix_suffix = (
        read_key_value_map(
            derivations_seg_dir / PREFIX_SUFFIX_SEGMENTATIONS_FILENAME,
            "word",
            "morphs",
        )
        if (
            derivations_seg_dir / PREFIX_SUFFIX_SEGMENTATIONS_FILENAME
        ).is_file()
        else {}
    )
    splits = DerivationalSplits(prefix, suffix, prefix_suffix)
    comp_path = compounds_dir / COMPOUNDS_O_FILENAME
    compounds: dict[str, tuple[str, str, str]] = {}
    if comp_path.is_file():
        for word, before, chain, after in read_columns(
            comp_path, ("word", "before", "chain", "after")
        ):
            compounds[word] = (before, chain, after)
    segmented = set(prefix) | set(suffix) | set(prefix_suffix) | set(compounds)
    spans = {
        word: build_lemma_spans(word, splits, compounds) for word in segmented
    }
    return spans, set(compounds)


def open_tables(
    stack: ExitStack,
    out: Path,
    public_sources: int,
) -> OutputTables:
    """Open the output tables of the stage in ``stack``."""

    def table(
        name: str, columns: list[str], subdir: str = ""
    ) -> SampledTsvWriter:
        directory = out / subdir
        return SampledTsvWriter(
            stack,
            (directory / name, sample_path_of(directory / name)),
            columns,
            public_sources=public_sources,
        )

    typed_writer = TypedSegmentsWriter(out / TYPED_SEGMENTS_FILENAME)
    stack.callback(typed_writer.close)
    return OutputTables(
        segmentations=table(INFLECTION_SEGMENTATIONS_FILENAME, INFL_COLUMNS),
        proper_segmentations=table(
            PROPER_INFLECTION_SEGMENTATIONS_FILENAME, INFL_COLUMNS
        ),
        propagated=table(PROPAGATED_SEGMENTATIONS_FILENAME, PROP_COLUMNS),
        adverbs=table(ADVERB_SEGMENTATIONS_FILENAME, ADV_COLUMNS),
        uninflected=table(UNINFLECTED_WORDS_FILENAME, UNINFLECTED_COLUMNS),
        non_alpha=table(
            "non_alphabetic_endings.tsv", NON_ALPHA_COLUMNS, "deferred"
        ),
        alternations=table("alternations.tsv", ALT_COLUMNS, "linguistic"),
        typed_segments=typed_writer,
    )


def group_paradigms(pairs: Iterable[tuple[str, str]]) -> dict[str, set[str]]:
    """Group the words of ``pairs`` by their lemma."""
    paradigms: defaultdict[str, set[str]] = defaultdict(set)
    for word, lemma in pairs:
        paradigms[lemma].add(word)
    return paradigms


def description() -> str:
    """Return the description written to the stage summary."""
    return (
        "Consonant-preserving inflectional segmentation of Stage 02 "
        "inflections.tsv, proper_name_inflections.tsv, and citation "
        "forms from identity_forms.tsv, with data-driven paradigm "
        "prefix discovery (nie+, naj+), agglutinative verb clitic "
        "peeling (+by, +m, +ś, +em, +eś, +śmy, +ście), orthographic "
        "separator handling (hyphen/apostrophe), propagation of Stage "
        "03b/03c cuts, and deadjectival adverb segmentation."
    )


def load_inflection_inputs(
    opts: InflectionalSegmentationOptions,
) -> InflectionInputs:
    """Load the Stage 02 inputs and build the citation pairs."""
    relations = opts.word_relations_dir
    pairs, tags_by_pair, pair_meta = load_tagged_pairs_with_meta(
        relations / INFLECTIONS_FILENAME
    )
    proper_pairs, _, proper_pair_meta = load_tagged_pairs_with_meta(
        relations / PROPER_NAME_INFLECTIONS_FILENAME,
        include_tags=False,
    )

    paradigms: defaultdict[str, set[str]] = defaultdict(set)
    active_words = load_active_deriv_words(relations)
    for word, lemma, _ in pairs:
        paradigms[lemma].add(word)
        active_words.add(word)
        active_words.add(lemma)
    proper_paradigms = group_paradigms(
        (w, lemma) for w, lemma, _ in proper_pairs
    )

    identity_pos, identity_sources, identity_rich = load_identity_forms(
        relations
    )
    citation_pairs = [
        (word, word, identity_sources.get((word,), 0))
        for word in sorted(identity_pos)
        if word in paradigms
    ]
    proper_citation_pairs = [
        (word, word, identity_sources.get((word,), 0))
        for word, pos in sorted(identity_pos.items())
        if pos == "proper"
        and word in proper_paradigms
        and word not in paradigms
    ]
    return InflectionInputs(
        pairs=pairs,
        tags_by_pair=tags_by_pair,
        proper_pairs=proper_pairs,
        paradigms=paradigms,
        proper_paradigms=proper_paradigms,
        active_words=active_words,
        identity_pos=identity_pos,
        identity_sources=identity_sources,
        citation_pairs=citation_pairs,
        proper_citation_pairs=proper_citation_pairs,
        pair_meta=pair_meta,
        proper_pair_meta=proper_pair_meta,
        identity_rich=identity_rich,
    )


def discover_inflection_rules(
    inputs: InflectionInputs,
    opts: InflectionalSegmentationOptions,
    base_cuts: dict[str, set[int]],
) -> tuple[InflectionRules, InflectionRules]:
    """Discover common and proper inflection rules without I/O."""
    prefixes = discover_paradigm_prefixes(
        inputs.paradigms, opts.min_prefix_lemmas
    )
    verb_buckets = collect_verb_buckets(inputs.tags_by_pair)
    cond_clitics, person_clitics = discover_clitics(
        verb_buckets, opts.min_clitic_lemmas
    )
    stems_by_lemma = {
        lemma: base_stem(lemma, forms)
        for lemma, forms in inputs.paradigms.items()
    }
    proper_stems = {
        lemma: base_stem(lemma, forms)
        for lemma, forms in inputs.proper_paradigms.items()
    }
    rules = InflectionRules(
        stems_by_lemma=stems_by_lemma,
        prefixes=prefixes,
        cond_clitics=cond_clitics,
        person_clitics=person_clitics,
        verb_buckets=verb_buckets,
        base_cuts=base_cuts,
    )
    proper_rules = InflectionRules(stems_by_lemma=proper_stems)
    return rules, proper_rules


def build_contexts(
    inputs: InflectionInputs,
    opts: InflectionalSegmentationOptions,
    tables: OutputTables,
    counters: BuildCounters,
) -> tuple[
    ProcessingContext,
    ProcessingContext,
    tuple[str, ...],
    tuple[str, ...],
    tuple[str, ...],
]:
    """Build both contexts and the data used by the summary."""
    base_cuts = load_base_cuts(opts.derivations_seg_dir, opts.compounds_dir)
    lemma_spans, compounds = load_lemma_spans(
        opts.derivations_seg_dir, opts.compounds_dir
    )
    rules, proper_rules = discover_inflection_rules(inputs, opts, base_cuts)
    inputs.tags_by_pair.clear()
    inputs.paradigms.clear()
    inputs.proper_paradigms.clear()
    ctx = ProcessingContext(
        stems_by_lemma=rules.stems_by_lemma,
        prefixes=rules.prefixes,
        cond_clitics=rules.cond_clitics,
        person_clitics=rules.person_clitics,
        verb_buckets=rules.verb_buckets,
        base_cuts=rules.base_cuts,
        tables=tables,
        counters=counters,
        opts=opts,
        lemma_spans=lemma_spans,
        compounds=compounds,
        pair_meta=inputs.pair_meta,
        identity_rich=inputs.identity_rich,
        identity_pos=inputs.identity_pos,
    )
    proper_ctx = ProcessingContext.for_proper_names(
        stems_by_lemma=proper_rules.stems_by_lemma,
        tables=tables,
        counters=counters,
        opts=opts,
    )
    proper_ctx.pair_meta = inputs.proper_pair_meta
    proper_ctx.identity_rich = inputs.identity_rich
    return (
        ctx,
        proper_ctx,
        rules.prefixes,
        rules.cond_clitics,
        rules.person_clitics,
    )


def iter_sorted_pairs(
    pairs: Sequence[tuple[str, str, int]],
    citations: Sequence[tuple[str, str, int]],
) -> Iterator[tuple[str, str, int]]:
    """Merge ``pairs`` and ``citations`` in sorted order."""
    is_sorted = all(pairs[i] <= pairs[i + 1] for i in range(len(pairs) - 1))
    if is_sorted:
        yield from heapq.merge(pairs, citations)
    else:
        yield from sorted((*pairs, *citations))


def process_all(
    inputs: InflectionInputs,
    ctx: ProcessingContext,
    proper_ctx: ProcessingContext,
) -> None:
    """Run the three processing loops of the stage."""
    rules = rules_from_context(ctx)
    for word, lemma, mask in iter_sorted_pairs(
        inputs.pairs, inputs.citation_pairs
    ):
        process_pair((word, lemma), mask, ctx, is_proper=False, rules=rules)
    if ctx.tables.typed_segments is not None:
        ctx.tables.typed_segments.mark_stream_boundary()
    proper_rules = rules_from_context(proper_ctx)
    for word, lemma, mask in iter_sorted_pairs(
        inputs.proper_pairs, inputs.proper_citation_pairs
    ):
        process_pair(
            (word, lemma),
            mask,
            proper_ctx,
            is_proper=True,
            rules=proper_rules,
        )
    if ctx.tables.typed_segments is not None:
        ctx.tables.typed_segments.mark_stream_boundary()
    adj_by_stem = build_adj_stem_map(ctx.stems_by_lemma, inputs.identity_pos)
    process_uninflected_identities(
        inputs.identity_pos,
        inputs.identity_sources,
        inputs.active_words,
        adj_by_stem,
        ctx,
    )


def write_count_tables(
    out: Path,
    counters: BuildCounters,
    public_sources: int,
    opts: InflectionalSegmentationOptions,
) -> dict[str, dict[str, object]]:
    """Write the prefix, clitic, ending, and stem count tables."""
    sampling = TsvSampling(public_sources, opts.uninflected_sample_modulus)
    tables = (
        (
            PREFIXES_FILENAME,
            "prefixes",
            counters.prefixes,
            counters.morph_sources["prefixes"],
        ),
        (
            "clitics.tsv",
            "clitics",
            counters.clitics,
            counters.morph_sources["clitics"],
        ),
        (
            "endings.tsv",
            "endings",
            counters.endings,
            counters.morph_sources["endings"],
        ),
        (
            STEMS_FILENAME,
            "stems",
            counters.stems,
            counters.morph_sources["stems"],
        ),
    )
    summaries: dict[str, dict[str, object]] = {}
    for filename, key, counts, sources in tables:
        summaries[key] = write_count_table(
            out, out / filename, counts, sources, sampling
        )
    return summaries


def inflection_summary(  # noqa: PLR0913
    *,
    out: Path,
    infl_path: Path,
    inputs: InflectionInputs,
    prefixes: tuple[str, ...],
    cond_clitics: tuple[str, ...],
    person_clitics: tuple[str, ...],
    tables: OutputTables,
    counters: BuildCounters,
    count_summaries: dict[str, dict[str, object]],
    removed_urls_summary: dict[str, object],
) -> dict[str, object]:
    """Build the ``SUMMARY.yaml`` mapping of the stage."""
    return {
        "stage": INFLECTIONAL_SEG_DIRNAME,
        "description": description(),
        "upstream_stage": {
            "stage": "02_word_relations",
            "file": str(infl_path),
            "inflection_rows": len(inputs.pairs),
            "proper_inflection_rows": len(inputs.proper_pairs),
            "citation_rows": len(inputs.citation_pairs),
            "proper_citation_rows": len(inputs.proper_citation_pairs),
            "sha256": compute_sha256(infl_path),
        },
        "discovered_prefixes": list(prefixes),
        "discovered_clitics": {
            "conditional": list(cond_clitics),
            "personal": list(person_clitics),
        },
        "stats": {
            "clean_rows": tables.segmentations.rows,
            "proper_clean_rows": tables.proper_segmentations.rows,
            "citation_rows": counters.citation,
            "prefixed_rows": counters.prefixed,
            "separated_rows": counters.separated,
            "separators": dict(sorted(counters.separators.items())),
            "clitic_rows": counters.clitic_rows,
            "clitics": dict(sorted(counters.clitics.items())),
            "zero_ending_rows": counters.zero_ending,
            "propagated_rows": tables.propagated.rows,
            "adverb_rows": tables.adverbs.rows,
            "uninflected_rows": tables.uninflected.rows,
            "unique_stems": len(counters.stems),
            "unique_endings": len(counters.endings),
        },
        "tables": {
            "inflection_segmentations": tables.segmentations.summary(out),
            "proper_inflection_segmentations": (
                tables.proper_segmentations.summary(out)
            ),
            "propagated_segmentations": tables.propagated.summary(out),
            "adverb_segmentations": tables.adverbs.summary(out),
            "uninflected_words": tables.uninflected.summary(out),
            "prefixes": count_summaries["prefixes"],
            "clitics": count_summaries["clitics"],
            "endings": count_summaries["endings"],
            "stems": count_summaries["stems"],
        },
        "deferred": {
            "non_alphabetic_endings": tables.non_alpha.summary(out),
        },
        "linguistic": {
            "reasons": dict(sorted(counters.linguistic.items())),
            "alternations": tables.alternations.summary(out),
        },
        "removed": {
            "urls": removed_urls_summary,
        },
    }


def inflection_result(
    *,
    tables: OutputTables,
    counters: BuildCounters,
    removed_urls_path: Path,
    summary_path: Path,
    elapsed_seconds: float,
) -> InflectionalSegmentationResult:
    """Assemble the result of a completed segmentation."""
    return InflectionalSegmentationResult(
        segmentations_path=tables.segmentations.path,
        proper_segmentations_path=tables.proper_segmentations.path,
        propagated_path=tables.propagated.path,
        adverbs_path=tables.adverbs.path,
        uninflected_path=tables.uninflected.path,
        alternations_path=tables.alternations.path,
        non_alpha_path=tables.non_alpha.path,
        removed_urls_path=removed_urls_path,
        summary_path=summary_path,
        clean_rows=tables.segmentations.rows,
        proper_clean_rows=tables.proper_segmentations.rows,
        citation_rows=counters.citation,
        prefixed_rows=counters.prefixed,
        separated_rows=counters.separated,
        clitic_rows=counters.clitic_rows,
        zero_ending_rows=counters.zero_ending,
        propagated_rows=tables.propagated.rows,
        adverb_rows=tables.adverbs.rows,
        uninflected_rows=tables.uninflected.rows,
        non_alpha_rows=tables.non_alpha.rows,
        removed_url_rows=len(counters.removed_urls),
        linguistic=dict(sorted(counters.linguistic.items())),
        prefixes=dict(sorted(counters.prefixes.items())),
        separators=dict(sorted(counters.separators.items())),
        clitics=dict(sorted(counters.clitics.items())),
        unique_stems=len(counters.stems),
        unique_endings=len(counters.endings),
        elapsed_seconds=elapsed_seconds,
    )


@atomic_stage(InflectionalSegmentationOptions)
def segment_inflections(
    options: InflectionalSegmentationOptions | None = None,
) -> InflectionalSegmentationResult:
    """Segment inflections and propagate derivational/compound cuts."""
    t0 = time.perf_counter()
    opts = (
        options if options is not None else InflectionalSegmentationOptions()
    )
    out = opts.output_dir
    summary_path = prepare_output_dir(out)
    public_sources = public_source_mask(opts.sources_dir)

    inputs = load_inflection_inputs(opts)
    infl_path = opts.word_relations_dir / INFLECTIONS_FILENAME
    counters = BuildCounters()

    with ExitStack() as stack:
        tables = open_tables(stack, out, public_sources)
        ctx, proper_ctx, prefixes, cond_clitics, person_clitics = (
            build_contexts(inputs, opts, tables, counters)
        )
        process_all(inputs, ctx, proper_ctx)

    count_summaries = write_count_tables(out, counters, public_sources, opts)
    removed_urls_path = out / "removed" / "urls.tsv"
    removed_urls_summary = write_tsv_summary(
        out,
        removed_urls_path,
        URL_COLUMNS,
        counters.removed_urls,
        TsvSampling(public_sources, opts.non_alpha_sample_modulus),
    )

    summary = inflection_summary(
        out=out,
        infl_path=infl_path,
        inputs=inputs,
        prefixes=prefixes,
        cond_clitics=cond_clitics,
        person_clitics=person_clitics,
        tables=tables,
        counters=counters,
        count_summaries=count_summaries,
        removed_urls_summary=removed_urls_summary,
    )
    write_summary_yaml(summary_path, summary)
    return inflection_result(
        tables=tables,
        counters=counters,
        removed_urls_path=removed_urls_path,
        summary_path=summary_path,
        elapsed_seconds=round(time.perf_counter() - t0, 2),
    )
