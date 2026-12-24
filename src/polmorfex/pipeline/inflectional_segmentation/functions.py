"""Functions of the ``inflectional_segmentation`` stage."""

import heapq
import time
from collections import Counter, defaultdict
from contextlib import ExitStack
from typing import TYPE_CHECKING

from polmorfex.core.constants import EMPTY_CELL
from polmorfex.core.io import (
    TsvSampling,
    atomic_stage,
    prepare_output_dir,
    read_columns,
    read_key_value_map,
    read_tsv_header,
    source_columns,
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
    COMPOUNDS_O_FILENAME,
    DERIV_RELATION_FILES,
    DERIV_SEGMENTATION_FILES,
    IDENTITY_FORMS_FILENAME,
    INFLECTIONS_FILENAME,
)
from polmorfex.core.source_flags import (
    INFLECTION_SOURCES,
    mask_from_csv,
    mask_from_flags,
    public_source_mask,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence
    from pathlib import Path

    from polmorfex.core.types import Pair
    from polmorfex.pipeline.types import (
        MaskedPair,
        SlotKey,
        VerbBuckets,
    )
from polmorfex.pipeline.inflectional_segmentation.build_counters import (
    BuildCounters,
)
from polmorfex.pipeline.inflectional_segmentation.constants import (
    MAX_CLITIC_LEN,
    MAX_PREFIX_LEN,
    MIN_INFINITIVE_LEN,
    MIN_TAG_PARTS,
    URL_COLUMNS,
)
from polmorfex.pipeline.inflectional_segmentation.dataclasses import (
    IdentityClassification,
    InflectionalSegmentationOptions,
    InflectionRules,
    PairClassification,
)
from polmorfex.pipeline.inflectional_segmentation.inflection_inputs import (
    InflectionInputs,
)
from polmorfex.pipeline.inflectional_segmentation.named_tuples import (
    IdentityForms,
    TaggedPairs,
)
from polmorfex.pipeline.inflectional_segmentation.output_tables import (
    OutputTables,
)
from polmorfex.pipeline.inflectional_segmentation.processing_context import (
    ProcessingContext,
)

from .inflectional_segmentation_result import (
    InflectionalSegmentationResult,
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


def load_identity_forms(word_relations_dir: Path) -> IdentityForms:
    """Load POS and source masks of identity forms in one pass."""
    path = word_relations_dir / IDENTITY_FORMS_FILENAME
    if not path.is_file():
        return IdentityForms({}, {})
    header = read_tsv_header(path)
    csv_cols, flag_cols = source_columns(header)
    columns = (
        "word",
        "pos",
        *(header[i] for i in csv_cols),
        *(header[i] for i, _ in flag_cols),
    )
    identity_pos: dict[str, str] = {}
    identity_sources: dict[tuple[str, ...], int] = {}
    csv_count = len(csv_cols)
    for word, pos, *values in read_columns(path, columns):
        identity_pos[word] = pos
        if csv_cols or flag_cols:
            key = (word,)
            mask = identity_sources.get(key, 0)
            for value in values[:csv_count]:
                mask |= mask_from_csv(value)
            for (_, bit), value in zip(
                flag_cols, values[csv_count:], strict=True
            ):
                if value == "1":
                    mask |= bit
            identity_sources[key] = mask
    return IdentityForms(identity_pos, identity_sources)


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


def load_tagged_pairs(
    path: Path,
    *,
    include_tags: bool = True,
) -> TaggedPairs:
    """Load inflection pairs with their sources and optional tags."""
    if not path.is_file():
        return TaggedPairs([], {})
    header = read_tsv_header(path)
    sources = tuple(
        source for source in INFLECTION_SOURCES if source.column in header
    )
    flags = tuple(source.column for source in sources)
    tags = ("tags",) if include_tags and "tags" in header else ()
    columns = ("word", "base_lemma", *tags, *flags)
    pairs: list[MaskedPair] = []
    tags_by_pair: dict[Pair, str] = {}
    tag_offset = len(tags)
    for word, lemma, *tail in read_columns(path, columns):
        mask = mask_from_flags(tail[tag_offset:], sources)
        pairs.append((word, lemma, mask))
        if tags and tail[0] and tail[0] != EMPTY_CELL:
            tags_by_pair[word, lemma] = tail[0]
    return TaggedPairs(pairs, tags_by_pair)


def collect_verb_buckets(
    tags_by_pair: dict[Pair, str],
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


def classify_pair(
    pair: Pair,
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


def group_paradigms(pairs: Iterable[Pair]) -> dict[str, set[str]]:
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


def inflection_result(
    *,
    tables: OutputTables,
    counters: BuildCounters,
    removed_urls_path: Path,
    summary_path: Path,
    elapsed_seconds: float,
) -> InflectionalSegmentationResult:
    """Assemble the result of a completed segmentation."""
    return InflectionalSegmentationResult.from_run(
        tables=tables,
        counters=counters,
        removed_urls_path=removed_urls_path,
        summary_path=summary_path,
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

    inputs = InflectionInputs.load(opts)
    infl_path = opts.word_relations_dir / INFLECTIONS_FILENAME
    counters = BuildCounters()

    with ExitStack() as stack:
        tables = OutputTables.open(stack, out, public_sources)
        ctx, proper_ctx = ProcessingContext.build(
            inputs, opts, tables, counters
        )
        ctx.process_all(inputs, proper_ctx)

    count_summaries = counters.write_count_tables(out, public_sources, opts)
    removed_urls_path = out / "removed" / "urls.tsv"
    removed_urls_summary = write_tsv_summary(
        out,
        removed_urls_path,
        URL_COLUMNS,
        counters.removed_urls,
        TsvSampling(public_sources, opts.non_alpha_sample_modulus),
    )

    summary = ctx.build_summary(
        inputs, infl_path, count_summaries, removed_urls_summary
    )
    write_summary_yaml(summary_path, summary)
    return InflectionalSegmentationResult.from_run(
        tables=tables,
        counters=counters,
        removed_urls_path=removed_urls_path,
        summary_path=summary_path,
        elapsed_seconds=round(time.perf_counter() - t0, 2),
    )
