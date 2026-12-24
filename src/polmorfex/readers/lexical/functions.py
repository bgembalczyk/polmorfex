"""Helper functions shared by the lexical source readers."""

from typing import TYPE_CHECKING, Any

from polmorfex.core.morphology import MORPH_SEPARATOR
from polmorfex.readers.base import (
    COMMON_NAME,
    Entry,
    joined,
    single_word,
    tab_meta,
)
from polmorfex.readers.base.entry import (
    Analysis,
    Feature,
)
from polmorfex.readers.lexical.constants import (
    KAIKKI_AFFIX_POS,
    KAIKKI_AFFIXED,
    KAIKKI_BORROWED,
    KAIKKI_LISTS,
    KAIKKI_MIN_ETY_PARTS,
    KAIKKI_POS,
    KAIKKI_QUALIFIERS,
    KAIKKI_SKIPPED,
    KAIKKI_WORD_LISTS,
)
from polmorfex.readers.lexical.kaikki_rich import (
    kaikki_affix_info,
    kaikki_categories,
    kaikki_etymology,
    kaikki_relations,
    kaikki_senses,
    kaikki_templates,
    parse_kaikki_forms,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from polmorfex.core.types import RelationKey


def qualifiers(tags: Iterable[str]) -> str:
    """Join the known labels; Polish abbreviations stay as they are."""
    found = {
        KAIKKI_QUALIFIERS.get(tag, tag if tag.endswith(".") else "")
        for tag in tags
    }
    return joined(found)


def affix_kind(part: str) -> str:
    """Classify a hyphen-marked affix as prefix, suffix or interfix."""
    if part.startswith("-"):
        return "interfix" if part.endswith("-") else "suffix"
    return "prefix" if part.endswith("-") else ""


def etymology(templates: list[dict[str, Any]]) -> tuple[str, str, str]:
    """Return the formations, affixes and source languages."""
    formations: set[str] = set()
    affixes: set[str] = set()
    origins: set[str] = set()
    for template in templates:
        name = template["name"]
        args: dict[str, Any] = template.get("args", {})
        numbered = [args[k] for k in sorted(args, key=len) if k.isdigit()]
        if len(numbered) < KAIKKI_MIN_ETY_PARTS or numbered[0] != "pl":
            continue
        rest = numbered[1:]
        if name in ("ety", "etymon"):
            name, rest = rest[0].removeprefix(":"), rest[1:]
        if name in KAIKKI_BORROWED:
            # ``{bor|pl|de|Fahrt}`` or ``{ety|pl|:bor|de:Fahrt}``.
            code = rest[0].partition(":")[0] if rest else ""
            origins.add(code)
        elif name in KAIKKI_AFFIXED:
            parts = [part.partition("<")[0] for part in rest]
            kinds = [(part, affix_kind(part)) for part in parts if part]
            if not any(kind for _, kind in kinds):
                continue
            # A lone affix names no base.
            if len(kinds) > 1:
                formations.add(MORPH_SEPARATOR.join(part for part, _ in kinds))
            affixes.update(
                f"{part.strip('-')}:{kind}" for part, kind in kinds if kind
            )
    return joined(formations), joined(affixes), joined(origins)


def _kaikki_holder_links(
    holder: dict[str, Any], headword: str, lists: tuple[str, ...]
) -> Iterator[RelationKey]:
    """Yield the word-list relations of a single Kaikki holder."""
    for name in lists:
        relation, listed_first = KAIKKI_LISTS[name]
        for item in holder.get(name, []):
            if word := single_word(item.get("word", "")):
                pair = (word, headword) if listed_first else (headword, word)
                yield *pair, relation


def kaikki_links(
    data: dict[str, Any], headword: str, lists: tuple[str, ...]
) -> tuple[RelationKey, ...]:
    """Collect word-list relations for a Kaikki headword."""
    # The English edition also lists words under each sense.
    return tuple(
        link
        for holder in (data, *data.get("senses", []))
        for link in _kaikki_holder_links(holder, headword, lists)
    )


def kaikki_tags(data: dict[str, Any]) -> list[str]:
    """Collect entry-level and sense-level tags of a Kaikki object."""
    tags = list(data.get("tags", [])) + list(data.get("raw_tags", []))
    for sense in data.get("senses", []):
        tags += sense.get("tags", []) + sense.get("raw_tags", [])
    return tags


def kaikki_affix_entry(
    data: dict[str, Any],
    form_source: str | None,
    lists: tuple[str, ...],
) -> Entry:
    """Build an ``Entry`` with ``AffixInfo`` for a Kaikki affix."""
    title = data["word"].strip()
    raw_pos = data.get("pos", "")
    formation, affix, origin = etymology(data.get("etymology_templates", []))
    affix_mark = f"{title.strip('-')}:{raw_pos}"
    affix = f"{affix_mark}|{affix}" if affix else affix_mark
    parsed = parse_kaikki_forms(data, title, "", form_source)
    cat_labels, cat_fields = kaikki_categories(data)
    head_analysis = Analysis(
        title,
        pos=raw_pos,
        tag=data.get("pos_title", ""),
        features=tuple(Feature("tag", tag) for tag in data.get("tags", [])),
        qualifiers=tuple(data.get("raw_tags", [])),
        form=title,
    )
    return Entry(
        "",
        pos=raw_pos,
        qualifiers=qualifiers(kaikki_tags(data)),
        affix=affix,
        formation=formation,
        origin=origin,
        analyses=(
            head_analysis,
            *(analysis for _, _, _, analysis, _ in parsed.word_forms),
            *parsed.phrase_analyses,
        ),
        senses=kaikki_senses(data),
        templates=(*kaikki_templates(data), *parsed.table_templates),
        etymology=kaikki_etymology(data, origin),
        relations=(
            *kaikki_relations(data, title, lists),
            *(rel for _, _, _, _, rel in parsed.word_forms),
            *parsed.phrase_relations,
        ),
        affix_info=kaikki_affix_info(
            data, title, raw_pos, origin, form_source
        ),
        fields=cat_fields,
        labels=cat_labels,
    )


def kaikki_entries(
    data: dict[str, Any], form_source: str | None, lists: tuple[str, ...]
) -> Iterator[tuple[Entry, str]]:
    """Convert a Kaikki object into entries with their native fields."""
    title = data["word"].strip()
    raw_pos = data.get("pos", "")
    if not title or raw_pos in KAIKKI_SKIPPED:
        return
    if raw_pos in KAIKKI_AFFIX_POS:
        yield kaikki_affix_entry(data, form_source, lists), "word"
        return
    headword = single_word(data["word"])
    pos = KAIKKI_POS.get(raw_pos, "")
    senses = data.get("senses", [])
    lemma = headword
    # An entry that only describes a form belongs to another lemma.
    if senses and all(sense.get("form_of") for sense in senses):
        lemma = single_word(senses[0]["form_of"][0].get("word", ""))
    formation, affix, origin = etymology(data.get("etymology_templates", []))
    parsed = parse_kaikki_forms(data, title, headword, form_source)
    cat_labels, cat_fields = kaikki_categories(data)
    head_analysis = Analysis(
        lemma or title,
        pos=raw_pos,
        tag=data.get("pos_title", ""),
        features=tuple(Feature("tag", tag) for tag in data.get("tags", [])),
        qualifiers=tuple(data.get("raw_tags", [])),
        form=title if not headword else "",
    )
    yield (
        Entry(
            headword,
            lemma,
            pos,
            qualifiers=qualifiers(kaikki_tags(data)),
            affix=affix,
            formation=formation,
            origin=origin,
            links=kaikki_links(data, headword, lists) if headword else (),
            analyses=(head_analysis, *parsed.phrase_analyses),
            senses=kaikki_senses(data),
            templates=(*kaikki_templates(data), *parsed.table_templates),
            etymology=kaikki_etymology(data, origin),
            relations=(
                *kaikki_relations(data, title, lists),
                *parsed.phrase_relations,
            ),
            fields=cat_fields,
            labels=cat_labels,
        ),
        "word",
    )
    for word, form, inflected, analysis, relation in parsed.word_forms:
        yield (
            Entry(
                word,
                headword if (inflected and headword) else "",
                pos if (inflected and headword) else "",
                qualifiers=qualifiers(
                    form.get("tags", []) + form.get("raw_tags", [])
                ),
                analyses=(analysis,),
                relations=(relation,),
            ),
            "forms",
        )
    if not headword:
        return
    for name in KAIKKI_WORD_LISTS:
        for item in data.get(name, []):
            if word := single_word(item.get("word", "")):
                yield Entry(word), name


def kaikki_entry(
    data: dict[str, Any], form_source: str | None, lists: tuple[str, ...]
) -> Iterator[Entry]:
    """Convert one Kaikki JSON object into ``Entry`` records."""
    for entry, _ in kaikki_entries(data, form_source, lists):
        yield entry


# ------------------------------------------- Loanwords, affixes & slang


def tab_entry(parts: list[str]) -> Entry:
    """Normalize a single native Morfeusz data row."""
    form, lemma, tag, names, quals = (
        *(part.strip() for part in parts),
        "",
        "",
        "",
    )[:5]
    base, _, homonym = lemma.partition(":")
    category = "" if names == COMMON_NAME else names
    qualifiers = quals.replace(",", "|")
    return Entry(
        form,
        base,
        tag,
        category,
        qualifiers,
        inflection=((parts[1].split(":", 1)[0],), tab_meta(parts), tag),
        homonym=homonym,
        # Only where normalizing lost something: ``nazwa_pospolita``
        # is not the same as no category, ``a,b`` not as ``a|b``.
        source_category=names if names != category else "",
        source_qualifiers=quals if quals != qualifiers else "",
    )


def wiktionary_affix_entries(
    name: str, examples: str, kind: str
) -> Iterator[Entry]:
    """Normalize the examples attached to one affix."""
    for word in examples.split(","):
        if word != "-" and single_word(word):
            yield Entry(single_word(word), affix=f"{name}:{kind}")


# ----------------------------------------------------------------- CCPL
