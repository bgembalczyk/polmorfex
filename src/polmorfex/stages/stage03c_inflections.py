"""Stage 03c: segment inflections and propagate Stage 03a/03b cuts.

Reads strictly backward from ``02_word_relations/inflections.tsv``,
``02_word_relations/identity_forms.tsv``,
``02_word_relations/{derivations,ambiguous}.tsv``,
``03a_segmentations/{prefix,suffix}_segmentations.tsv`` and
``03b_words/compounds_o.tsv``. Never reads ``deferred/`` or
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
  Stage 03a/03b cuts, to ``propagated_segmentations.tsv``).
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

import time
from collections import Counter, defaultdict
from contextlib import ExitStack
from dataclasses import dataclass, field
from itertools import pairwise
from pathlib import Path
from typing import TYPE_CHECKING, TextIO

import yaml

from polmorfex.sources import compute_sha256
from polmorfex.stages.output import read_columns
from polmorfex.stages.sampling import in_canary_sample, in_pair_sample
from polmorfex.stages.stage02_tables import write_tsv
from polmorfex.stages.stage02_word_relations import (
    DEFAULT_OUTPUT_DIR as DEFAULT_STAGE02_DIR,
)
from polmorfex.stages.stage03a_segmentation import (
    DEFAULT_OUTPUT_DIR as DEFAULT_STAGE03A_DIR,
)
from polmorfex.stages.stage03b_words import (
    DEFAULT_OUTPUT_DIR as DEFAULT_STAGE03B_DIR,
)

if TYPE_CHECKING:
    from collections.abc import Iterable

DEFAULT_OUTPUT_DIR = Path("data/stages/03c_inflections")
DEFAULT_MIN_PREFIX_LEMMAS = 100
DEFAULT_MIN_STEM_LENGTH = 2
DEFAULT_MIN_ADVERB_STEM_LENGTH = 3
DEFAULT_SEGMENTATION_MODULUS = 1500
DEFAULT_PROPAGATED_MODULUS = 300
DEFAULT_ADVERB_MODULUS = 50
DEFAULT_UNINFLECTED_MODULUS = 25
DEFAULT_ALTERNATION_MODULUS = 500
DEFAULT_NON_ALPHA_MODULUS = 10

_SEPARATOR = "+"
_POLISH_VOWELS = frozenset("aąeęioóuy")
_ADVERB_SUFFIXES = ("ie", "o")
_ORTHO_SEPARATORS = ("-", "'", "\u2019")
_MAX_PREFIX_LEN = 4
_MAX_CLITIC_LEN = 5
_MIN_INFINITIVE_LEN = 2
_INFL_COLUMNS = [
    "word",
    "base_lemma",
    "prefix",
    "stem",
    "separator",
    "ending",
    "clitics",
    "morphs",
]
_PROP_COLUMNS = ["word", "base_lemma", "base_morphs", "morphs"]
_ADV_COLUMNS = [
    "word",
    "base_adj",
    "prefix",
    "stem",
    "suffix",
    "morphs",
    "propagated_morphs",
]
_UNINFLECTED_COLUMNS = ["word", "pos"]
_ALT_COLUMNS = ["word", "base_lemma", "stem", "reason"]
_NON_ALPHA_COLUMNS = ["word", "base_lemma", "prefix", "stem", "ending"]
_URL_COLUMNS = ["word", "base_lemma"]


@dataclass(frozen=True, slots=True)
class Stage03cOptions:
    """Paths and thresholds for Stage 03c."""

    stage02_dir: Path = DEFAULT_STAGE02_DIR
    stage03a_dir: Path = DEFAULT_STAGE03A_DIR
    stage03b_dir: Path = DEFAULT_STAGE03B_DIR
    output_dir: Path = DEFAULT_OUTPUT_DIR
    min_prefix_lemmas: int = DEFAULT_MIN_PREFIX_LEMMAS
    min_clitic_lemmas: int = DEFAULT_MIN_PREFIX_LEMMAS
    min_stem_length: int = DEFAULT_MIN_STEM_LENGTH
    min_adverb_stem_length: int = DEFAULT_MIN_ADVERB_STEM_LENGTH
    segmentation_sample_modulus: int = DEFAULT_SEGMENTATION_MODULUS
    proper_sample_modulus: int = DEFAULT_SEGMENTATION_MODULUS
    propagated_sample_modulus: int = DEFAULT_PROPAGATED_MODULUS
    adverb_sample_modulus: int = DEFAULT_ADVERB_MODULUS
    uninflected_sample_modulus: int = DEFAULT_UNINFLECTED_MODULUS
    alternation_sample_modulus: int = DEFAULT_ALTERNATION_MODULUS
    non_alpha_sample_modulus: int = DEFAULT_NON_ALPHA_MODULUS


@dataclass(frozen=True, slots=True)
class Stage03cResult:
    """Summary of a completed Stage 03c build."""

    segmentations_path: Path
    proper_segmentations_path: Path
    propagated_path: Path
    adverbs_path: Path
    uninflected_path: Path
    alternations_path: Path
    non_alpha_path: Path
    removed_urls_path: Path
    summary_path: Path
    clean_rows: int
    proper_clean_rows: int
    citation_rows: int
    prefixed_rows: int
    separated_rows: int
    clitic_rows: int
    zero_ending_rows: int
    propagated_rows: int
    adverb_rows: int
    uninflected_rows: int
    non_alpha_rows: int
    removed_url_rows: int
    linguistic: dict[str, int]
    prefixes: dict[str, int]
    separators: dict[str, int]
    clitics: dict[str, int]
    unique_stems: int
    unique_endings: int
    elapsed_seconds: float


class _SampledTable:
    """A TSV streamed row by row with a deterministic sample."""

    def __init__(
        self,
        stack: ExitStack,
        path: Path,
        sample_path: Path,
        columns: list[str],
    ) -> None:
        self.path = path
        self.sample_path = sample_path
        self.columns = columns
        self.rows = 0
        self.sample_rows = 0
        self._full = self._open(stack, path)
        self._sample = self._open(stack, sample_path)

    def _open(self, stack: ExitStack, path: Path) -> TextIO:
        path.parent.mkdir(parents=True, exist_ok=True)
        handle = stack.enter_context(
            path.open("w", encoding="utf-8", newline="\n")
        )
        handle.write("\t".join(self.columns) + "\n")
        return handle

    def write(self, values: tuple[str, ...], *, sampled: bool) -> None:
        line = "\t".join(values) + "\n"
        self._full.write(line)
        self.rows += 1
        if sampled:
            self._sample.write(line)
            self.sample_rows += 1

    def summary(self, root: Path, storage: str = "local") -> dict[str, object]:
        """Describe the closed files for ``SUMMARY.yaml``."""
        return {
            "path": self.path.relative_to(root).as_posix(),
            "storage": storage,
            "rows": self.rows,
            "bytes": self.path.stat().st_size,
            "sha256": compute_sha256(self.path),
            "columns": list(self.columns),
            "sample_file": {
                "path": self.sample_path.relative_to(root).as_posix(),
                "storage": "git",
                "rows": self.sample_rows,
                "sha256": compute_sha256(self.sample_path),
            },
        }


def _cut_positions(morphs: str) -> set[int]:
    positions: set[int] = set()
    cursor = 0
    parts = morphs.split(_SEPARATOR)
    for part in parts[:-1]:
        cursor += len(part)
        positions.add(cursor)
    return positions


def _render_cuts(word: str, cuts: Iterable[int]) -> str:
    inner = sorted({cut for cut in cuts if 0 < cut < len(word)})
    bounds = [0, *inner, len(word)]
    return _SEPARATOR.join(word[start:end] for start, end in pairwise(bounds))


def _load_base_cuts(
    stage03a_dir: Path,
    stage03b_dir: Path,
) -> dict[str, set[int]]:
    """Combine morpheme boundaries from Stage 03a and Stage 03b."""
    cuts_by_word: defaultdict[str, set[int]] = defaultdict(set)
    for filename in (
        "prefix_segmentations.tsv",
        "suffix_segmentations.tsv",
        "prefix_suffix_segmentations.tsv",
    ):
        path = stage03a_dir / filename
        if not path.is_file():
            continue
        for word, morphs in read_columns(path, ("word", "morphs")):
            cuts_by_word[word].update(_cut_positions(morphs))

    compounds_path = stage03b_dir / "compounds_o.tsv"
    if compounds_path.is_file():
        for word, before, chain, after in read_columns(
            compounds_path, ("word", "before", "chain", "after")
        ):
            parts = [part for part in (before, chain, after) if part]
            cuts_by_word[word].update(_cut_positions(_SEPARATOR.join(parts)))
    return dict(cuts_by_word)


def _load_identity_forms(stage02_dir: Path) -> dict[str, str]:
    path = stage02_dir / "identity_forms.tsv"
    if not path.is_file():
        return {}
    return {row[0]: row[1] for row in read_columns(path, ("word", "pos"))}


def _load_active_deriv_words(stage02_dir: Path) -> set[str]:
    words: set[str] = set()
    for filename in ("derivations.tsv", "ambiguous.tsv"):
        path = stage02_dir / filename
        if not path.is_file():
            continue
        for word, lemma in read_columns(path, ("word", "base_lemma")):
            words.add(word)
            words.add(lemma)
    return words


_MIN_TAG_PARTS = 3
type _SlotKey = tuple[str, str, str, str]
type _VerbBuckets = dict[str, dict[_SlotKey, set[str]]]


def _load_tagged_pairs(
    path: Path,
) -> tuple[list[tuple[str, str]], dict[tuple[str, str], str]]:
    if not path.is_file():
        return [], {}
    with path.open("r", encoding="utf-8") as handle:
        header = handle.readline().rstrip("\r\n").split("\t")
    pairs: list[tuple[str, str]] = []
    tags_by_pair: dict[tuple[str, str], str] = {}
    if "tags" in header:
        for word, lemma, tags in read_columns(
            path, ("word", "base_lemma", "tags")
        ):
            pair = (word, lemma)
            pairs.append(pair)
            if tags and tags != "-":
                tags_by_pair[pair] = tags
    else:
        for word, lemma in read_columns(path, ("word", "base_lemma")):
            pairs.append((word, lemma))
    return pairs, tags_by_pair


def _collect_verb_buckets(
    tags_by_pair: dict[tuple[str, str], str],
) -> _VerbBuckets:
    """Group ``praet`` and ``cond`` forms by person, number, gender."""
    buckets: defaultdict[str, defaultdict[_SlotKey, set[str]]] = defaultdict(
        lambda: defaultdict(set)
    )
    for (word, lemma), tag_str in tags_by_pair.items():
        for tag in tag_str.split("|"):
            parts = tag.split(":")
            if len(parts) < _MIN_TAG_PARTS or parts[0] not in {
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


def _find_suffix_step(
    forms: set[str],
    base_forms: set[str],
) -> set[str]:
    found: set[str] = set()
    for word in forms:
        for length in range(1, _MAX_CLITIC_LEN + 1):
            if len(word) > length + 1 and word[:-length] in base_forms:
                found.add(word[-length:])
                break
    return found


def _discover_clitics(
    verb_buckets: _VerbBuckets,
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
            cond_found |= _find_suffix_step(c_ter, p_ter)
            person_found |= _find_suffix_step(
                buckets.get(("cond", "pri_sec", num, gen), set()), c_ter
            )
            person_found |= _find_suffix_step(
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


def _match_clitic(
    word: str,
    ending: str,
    clitics: tuple[str, ...],
    base_forms: set[str],
) -> str | None:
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


def _peel_clitics(
    word: str,
    ending: str,
    buckets: dict[_SlotKey, set[str]] | None,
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
        matched = _match_clitic(cur_word, cur_ending, person_clitics, bases)
        if matched is not None:
            peeled.append(matched)
            cur_word = cur_word[: -len(matched)]
            cur_ending = cur_ending[: -len(matched)]

    cond_slots = [key for key in word_slots if key[0] == "cond"]
    if cond_slots:
        bases = set()
        for _, _, num, gen in cond_slots:
            bases.update(buckets.get(("praet", "ter", num, gen), ()))
        matched = _match_clitic(cur_word, cur_ending, cond_clitics, bases)
        if matched is not None:
            peeled.append(matched)
            cur_ending = cur_ending[: -len(matched)]

    peeled.reverse()
    return cur_ending, tuple(peeled)


def _discover_paradigm_prefixes(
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
            for length in range(1, _MAX_PREFIX_LEN + 1):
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


def _is_verb_infinitive_paradigm(lemma: str, forms: set[str]) -> bool:
    """Return True if ``lemma`` ending in ``ć`` is an infinitive."""
    if not lemma.endswith("ć") or len(lemma) < _MIN_INFINITIVE_LEN:
        return False
    stem_before_c = lemma[:-1]
    cut_index = len(stem_before_c)
    return any(
        word.startswith(stem_before_c)
        and len(word) >= len(lemma)
        and word[cut_index] not in {"c", "ć"}
        for word in forms
    )


def _base_stem(lemma: str, forms: set[str]) -> str:
    """Compute the consonant-preserving stem of ``lemma``."""
    stem = lemma[:-1] if _is_verb_infinitive_paradigm(lemma, forms) else lemma
    while len(stem) > 1 and stem[-1] in _POLISH_VOWELS:
        stem = stem[:-1]
    return stem


def _is_url_token(word: str, ending: str) -> bool:
    """Return True if ``word`` is a corpus URI/URL artifact."""
    return "://" in word or (ending.startswith(":") and "." in ending)


def _split_separated_inflection(
    word: str,
    lemma: str,
    prefix: str,
    stem: str,
    ending: str,
) -> tuple[str, str, str] | None:
    """Split ``(stem, sep, ending)`` around a hyphen or apostrophe."""
    body = word[len(prefix) :]
    for sep in _ORTHO_SEPARATORS:
        if body.startswith(lemma + sep):
            tail = body[len(lemma) + 1 :]
            if tail and tail.isalpha():
                return lemma, sep, tail
    if len(ending) > 1 and ending[0] in _ORTHO_SEPARATORS:
        tail = ending[1:]
        if tail.isalpha():
            return stem, ending[0], tail
    return None


def _split_inflection(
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


def _build_adj_stem_map(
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


def _match_deadjectival_adverb(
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
        for suffix in _ADVERB_SUFFIXES:
            if not rest.endswith(suffix):
                continue
            stem = rest.removesuffix(suffix)
            if len(stem) < min_stem_length:
                continue
            base_adj = adj_by_stem.get(stem)
            if base_adj is not None:
                return base_adj, prefix, stem, suffix
    return None


def _write_count_list(
    root: Path,
    path: Path,
    counts: Counter[str],
    storage: str,
) -> dict[str, object]:
    rows = [f"{morph}\t{count}" for morph, count in sorted(counts.items())]
    path.parent.mkdir(parents=True, exist_ok=True)
    write_tsv(path, ["morph", "words"], rows)
    return {
        "path": path.relative_to(root).as_posix(),
        "storage": storage,
        "rows": len(rows),
        "bytes": path.stat().st_size,
        "sha256": compute_sha256(path),
        "columns": ["morph", "words"],
    }


@dataclass(slots=True)
class _BuildCounters:
    citation: int = 0
    prefixed: int = 0
    separated: int = 0
    clitic_rows: int = 0
    zero_ending: int = 0
    linguistic: Counter[str] = field(default_factory=Counter)
    prefixes: Counter[str] = field(default_factory=Counter)
    separators: Counter[str] = field(default_factory=Counter)
    clitics: Counter[str] = field(default_factory=Counter)
    stems: Counter[str] = field(default_factory=Counter)
    endings: Counter[str] = field(default_factory=Counter)
    removed_urls: list[str] = field(default_factory=list)


@dataclass(slots=True)
class _OutputTables:
    segmentations: _SampledTable
    proper_segmentations: _SampledTable
    propagated: _SampledTable
    adverbs: _SampledTable
    uninflected: _SampledTable
    non_alpha: _SampledTable
    alternations: _SampledTable


@dataclass(slots=True)
class _ProcessingContext:
    stems_by_lemma: dict[str, str]
    prefixes: tuple[str, ...]
    cond_clitics: tuple[str, ...]
    person_clitics: tuple[str, ...]
    verb_buckets: _VerbBuckets
    base_cuts: dict[str, set[int]]
    tables: _OutputTables
    counters: _BuildCounters
    opts: Stage03cOptions


def _render_propagated(
    word: str,
    parts: tuple[str, str, str, str, tuple[str, ...]],
    lemma_cuts: set[int] | None,
) -> str:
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
    return _render_cuts(word, combined_cuts)


def _write_propagated(
    pair: tuple[str, str],
    parts: tuple[str, str, str, str, tuple[str, ...]],
    ctx: _ProcessingContext,
) -> None:
    word, lemma = pair
    lemma_cuts = ctx.base_cuts.get(lemma)
    if not lemma_cuts:
        return
    ctx.tables.propagated.write(
        (
            word,
            lemma,
            _render_cuts(lemma, lemma_cuts),
            _render_propagated(word, parts, lemma_cuts),
        ),
        sampled=in_pair_sample(
            word, lemma, ctx.opts.propagated_sample_modulus
        ),
    )


def _record_clean_counters(
    pair: tuple[str, str],
    parts: tuple[str, str, str, str, tuple[str, ...]],
    counters: _BuildCounters,
) -> None:
    word, lemma = pair
    prefix, stem, separator, ending, clitics = parts
    if word == lemma:
        counters.citation += 1
    if prefix:
        counters.prefixed += 1
        counters.prefixes[prefix] += 1
    if separator:
        counters.separated += 1
        counters.separators[separator] += 1
    if clitics:
        counters.clitic_rows += 1
        for clitic in clitics:
            counters.clitics[clitic] += 1
    if not ending:
        counters.zero_ending += 1
    counters.stems[stem] += 1
    counters.endings[ending] += 1


def _process_pair(
    pair: tuple[str, str],
    ctx: _ProcessingContext,
    *,
    is_proper: bool = False,
) -> None:
    word, lemma = pair
    stem = ctx.stems_by_lemma[lemma]
    opts = ctx.opts

    if len(stem) < opts.min_stem_length:
        ctx.counters.linguistic["short_stem"] += 1
        ctx.tables.alternations.write(
            (word, lemma, stem, "short_stem"),
            sampled=in_pair_sample(
                word, lemma, opts.alternation_sample_modulus
            ),
        )
        return

    split = _split_inflection(word, lemma, stem, ctx.prefixes)
    if split is None:
        ctx.counters.linguistic["stem_alternation"] += 1
        ctx.tables.alternations.write(
            (word, lemma, stem, "stem_alternation"),
            sampled=in_pair_sample(
                word, lemma, opts.alternation_sample_modulus
            ),
        )
        return

    prefix, ending = split
    separator = ""
    if ending and not ending.isalpha():
        if _is_url_token(word, ending):
            ctx.counters.removed_urls.append(f"{word}\t{lemma}")
            return
        sep_split = _split_separated_inflection(
            word, lemma, prefix, stem, ending
        )
        if sep_split is None:
            ctx.tables.non_alpha.write(
                (word, lemma, prefix, stem, ending),
                sampled=in_pair_sample(
                    word, lemma, opts.non_alpha_sample_modulus
                ),
            )
            return
        stem, separator, ending = sep_split

    clitics: tuple[str, ...] = ()
    if not is_proper and not separator and ending:
        ending, clitics = _peel_clitics(
            word,
            ending,
            ctx.verb_buckets.get(lemma),
            ctx.cond_clitics,
            ctx.person_clitics,
        )

    all_parts = (prefix, stem, separator, ending, clitics)
    morphs = _SEPARATOR.join(
        part for part in (prefix, stem, separator, ending, *clitics) if part
    )
    target_table = (
        ctx.tables.proper_segmentations
        if is_proper
        else ctx.tables.segmentations
    )
    modulus = (
        opts.proper_sample_modulus
        if is_proper
        else opts.segmentation_sample_modulus
    )
    target_table.write(
        (
            word,
            lemma,
            prefix,
            stem,
            separator,
            ending,
            _SEPARATOR.join(clitics),
            morphs,
        ),
        sampled=in_pair_sample(word, lemma, modulus),
    )
    _record_clean_counters(pair, all_parts, ctx.counters)
    if not is_proper:
        _write_propagated(pair, all_parts, ctx)


def _process_uninflected_identities(
    identity_pos: dict[str, str],
    active_words: set[str],
    adj_by_stem: dict[str, str],
    ctx: _ProcessingContext,
) -> None:
    opts = ctx.opts
    for word, pos in sorted(identity_pos.items()):
        if word in active_words or pos == "proper":
            continue
        poses = pos.split(",")
        if "R" in poses:
            match = _match_deadjectival_adverb(
                word,
                adj_by_stem,
                ctx.prefixes,
                opts.min_adverb_stem_length,
            )
            if match is not None:
                base_adj, prefix, stem, suffix = match
                morphs = _SEPARATOR.join(
                    part for part in (prefix, stem, suffix) if part
                )
                propagated = _render_propagated(
                    word,
                    (prefix, stem, "", suffix, ()),
                    ctx.base_cuts.get(base_adj),
                )
                ctx.tables.adverbs.write(
                    (word, base_adj, prefix, stem, suffix, morphs, propagated),
                    sampled=in_canary_sample(word, opts.adverb_sample_modulus),
                )
                continue
        ctx.tables.uninflected.write(
            (word, pos or "-"),
            sampled=in_canary_sample(word, opts.uninflected_sample_modulus),
        )


def build_stage03c(options: Stage03cOptions | None = None) -> Stage03cResult:
    """Segment Stage 02 inflections and propagate Stage 03a/03b cuts."""
    t0 = time.perf_counter()
    opts = options if options is not None else Stage03cOptions()
    out = opts.output_dir
    out.mkdir(parents=True, exist_ok=True)
    summary_path = out / "SUMMARY.yaml"
    summary_path.unlink(missing_ok=True)

    infl_path = opts.stage02_dir / "inflections.tsv"
    proper_path = opts.stage02_dir / "proper_name_inflections.tsv"
    pairs, tags_by_pair = _load_tagged_pairs(infl_path)
    proper_pairs, _ = _load_tagged_pairs(proper_path)

    paradigms: defaultdict[str, set[str]] = defaultdict(set)
    active_words = _load_active_deriv_words(opts.stage02_dir)
    for word, lemma in pairs:
        paradigms[lemma].add(word)
        active_words.add(word)
        active_words.add(lemma)

    proper_paradigms: defaultdict[str, set[str]] = defaultdict(set)
    for word, lemma in proper_pairs:
        proper_paradigms[lemma].add(word)

    identity_pos = _load_identity_forms(opts.stage02_dir)
    citation_pairs = [
        (word, word) for word in sorted(identity_pos) if word in paradigms
    ]
    proper_citation_pairs = [
        (word, word)
        for word, pos in sorted(identity_pos.items())
        if pos == "proper"
        and word in proper_paradigms
        and word not in paradigms
    ]

    prefixes = _discover_paradigm_prefixes(paradigms, opts.min_prefix_lemmas)
    verb_buckets = _collect_verb_buckets(tags_by_pair)
    cond_clitics, person_clitics = _discover_clitics(
        verb_buckets, opts.min_clitic_lemmas
    )
    stems_by_lemma = {
        lemma: _base_stem(lemma, forms) for lemma, forms in paradigms.items()
    }
    proper_stems = {
        lemma: _base_stem(lemma, forms)
        for lemma, forms in proper_paradigms.items()
    }
    adj_by_stem = _build_adj_stem_map(stems_by_lemma, identity_pos)
    base_cuts = _load_base_cuts(opts.stage03a_dir, opts.stage03b_dir)
    counters = _BuildCounters()

    with ExitStack() as stack:
        tables = _OutputTables(
            segmentations=_SampledTable(
                stack,
                out / "inflection_segmentations.tsv",
                out / "sample_inflection_segmentations.tsv",
                _INFL_COLUMNS,
            ),
            proper_segmentations=_SampledTable(
                stack,
                out / "proper_inflection_segmentations.tsv",
                out / "sample_proper_inflection_segmentations.tsv",
                _INFL_COLUMNS,
            ),
            propagated=_SampledTable(
                stack,
                out / "propagated_segmentations.tsv",
                out / "sample_propagated_segmentations.tsv",
                _PROP_COLUMNS,
            ),
            adverbs=_SampledTable(
                stack,
                out / "adverb_segmentations.tsv",
                out / "sample_adverb_segmentations.tsv",
                _ADV_COLUMNS,
            ),
            uninflected=_SampledTable(
                stack,
                out / "uninflected_words.tsv",
                out / "sample_uninflected_words.tsv",
                _UNINFLECTED_COLUMNS,
            ),
            non_alpha=_SampledTable(
                stack,
                out / "deferred" / "non_alphabetic_endings.tsv",
                out / "deferred" / "sample_non_alphabetic_endings.tsv",
                _NON_ALPHA_COLUMNS,
            ),
            alternations=_SampledTable(
                stack,
                out / "linguistic" / "alternations.tsv",
                out / "linguistic" / "sample_alternations.tsv",
                _ALT_COLUMNS,
            ),
        )
        ctx = _ProcessingContext(
            stems_by_lemma=stems_by_lemma,
            prefixes=prefixes,
            cond_clitics=cond_clitics,
            person_clitics=person_clitics,
            verb_buckets=verb_buckets,
            base_cuts=base_cuts,
            tables=tables,
            counters=counters,
            opts=opts,
        )
        for pair in sorted((*pairs, *citation_pairs)):
            _process_pair(pair, ctx, is_proper=False)
        proper_ctx = _ProcessingContext(
            stems_by_lemma=proper_stems,
            prefixes=(),
            cond_clitics=(),
            person_clitics=(),
            verb_buckets={},
            base_cuts={},
            tables=tables,
            counters=counters,
            opts=opts,
        )
        for pair in sorted((*proper_pairs, *proper_citation_pairs)):
            _process_pair(pair, proper_ctx, is_proper=True)
        _process_uninflected_identities(
            identity_pos, active_words, adj_by_stem, ctx
        )

    prefixes_summary = _write_count_list(
        out, out / "prefixes.tsv", counters.prefixes, "git"
    )
    clitics_summary = _write_count_list(
        out, out / "clitics.tsv", counters.clitics, "git"
    )
    endings_summary = _write_count_list(
        out, out / "endings.tsv", counters.endings, "git"
    )
    stems_summary = _write_count_list(
        out, out / "stems.tsv", counters.stems, "local"
    )
    removed_urls_path = out / "removed" / "urls.tsv"
    removed_urls_path.parent.mkdir(parents=True, exist_ok=True)
    write_tsv(removed_urls_path, _URL_COLUMNS, counters.removed_urls)
    removed_urls_summary = {
        "path": removed_urls_path.relative_to(out).as_posix(),
        "storage": "git",
        "rows": len(counters.removed_urls),
        "bytes": removed_urls_path.stat().st_size,
        "sha256": compute_sha256(removed_urls_path),
        "columns": list(_URL_COLUMNS),
    }

    summary = {
        "stage": "03c_inflections",
        "description": (
            "Consonant-preserving inflectional segmentation of Stage 02 "
            "inflections.tsv, proper_name_inflections.tsv, and citation "
            "forms from identity_forms.tsv, with data-driven paradigm "
            "prefix discovery (nie+, naj+), agglutinative verb clitic "
            "peeling (+by, +m, +ś, +em, +eś, +śmy, +ście), orthographic "
            "separator handling (hyphen/apostrophe), propagation of Stage "
            "03a/03b cuts, and deadjectival adverb segmentation."
        ),
        "upstream_stage": {
            "stage": "02_word_relations",
            "file": str(infl_path),
            "inflection_rows": len(pairs),
            "proper_inflection_rows": len(proper_pairs),
            "citation_rows": len(citation_pairs),
            "proper_citation_rows": len(proper_citation_pairs),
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
            "prefixes": prefixes_summary,
            "clitics": clitics_summary,
            "endings": endings_summary,
            "stems": stems_summary,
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
    summary_path.write_text(
        yaml.safe_dump(summary, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    return Stage03cResult(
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
        elapsed_seconds=round(time.perf_counter() - t0, 2),
    )
