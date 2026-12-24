"""Functions of the ``kaikki_rich`` package."""

import json
from typing import Any

from polmorfex.readers.base import single_word
from polmorfex.readers.base.entry import (
    AffixInfo,
    Analysis,
    Etymology,
    Feature,
    Relation,
    Sense,
    Template,
)
from polmorfex.readers.lexical.constants import (
    KAIKKI_ASPECT_TAGS,
    KAIKKI_DERIVATION_TAGS,
    KAIKKI_HISTORICAL_TAGS,
    KAIKKI_INFLECTION,
    KAIKKI_INFLECTION_TAGS,
    KAIKKI_LINK_PARTS,
    KAIKKI_LISTS,
    KAIKKI_REGIONAL_TAGS,
    KAIKKI_SYMMETRIC,
    KAIKKI_TABLE_META,
    KAIKKI_TEMPLATES,
)
from polmorfex.readers.lexical.kaikki_rich.dataclasses import ParsedForms
from polmorfex.readers.lexical.kaikki_rich.inflection_table_state import (
    InflectionTableState,
)


def texts(value: object) -> tuple[str, ...]:
    """Flatten a gloss or a list of them into texts."""
    if isinstance(value, str):
        return (value,)
    if isinstance(value, list):
        return tuple(text for item in value for text in texts(item))
    return ()


def words_of(items: object, key: str = "word") -> tuple[str, ...]:
    """Return the ``key`` of each object of a list, as text."""
    if not isinstance(items, list):
        return ()
    return tuple(
        item[key]
        for item in items
        if isinstance(item, dict) and isinstance(item.get(key), str)
    )


def extra_fields(items: object, field_name: str) -> list[Feature]:
    """Extract optional ``extra`` notes from ``form_of``/``alt_of``."""
    if not isinstance(items, list):
        return []
    found: list[Feature] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        extra = item.get("extra")
        if isinstance(extra, str) and extra:
            word = item.get("word", "")
            value = f"{word}: {extra}" if word else extra
            found.append(Feature(field_name, value))
    return found


def kaikki_senses(data: dict[str, Any]) -> tuple[Sense, ...]:
    """Return the senses of an entry, numbered as its page does."""
    senses = []
    for position, sense in enumerate(data.get("senses", []), start=1):
        qualifier = sense.get("qualifier")
        fields = (
            *extra_fields(sense.get("form_of"), "form_of_extra"),
            *extra_fields(sense.get("alt_of"), "alt_of_extra"),
        )
        senses.append(
            Sense(
                id=sense.get("id", ""),
                number=sense.get("sense_index") or str(position),
                glosses=texts(sense.get("glosses")),
                tags=tuple(sense.get("tags", ())),
                qualifiers=(
                    *sense.get("raw_tags", ()),
                    *((qualifier,) if isinstance(qualifier, str) else ()),
                ),
                categories=words_of(sense.get("categories"), "name"),
                topics=tuple(sense.get("topics", ())),
                sense_ids=tuple(sense.get("senseid", ())),
                form_of=words_of(sense.get("form_of")),
                alt_of=words_of(sense.get("alt_of")),
                fields=fields,
            )
        )
    return tuple(senses)


def kaikki_categories(
    data: dict[str, Any],
) -> tuple[tuple[str, ...], tuple[Feature, ...]]:
    """Return top-level category names and extra category metadata."""
    items = data.get("categories")
    if not isinstance(items, list) or not items:
        return (), ()
    labels: list[str] = []
    fields: list[Feature] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        name = item.get("name")
        if isinstance(name, str) and name:
            labels.append(name)
        if len(item) > 1:
            fields.append(
                Feature(
                    "category",
                    json.dumps(
                        item,
                        ensure_ascii=False,
                        separators=(",", ":"),
                        sort_keys=True,
                    ),
                )
            )
    return tuple(labels), tuple(fields)


def kaikki_templates(data: dict[str, Any]) -> tuple[Template, ...]:
    """Return the head, inflection and etymology templates."""
    return tuple(
        Template(
            kind,
            template["name"],
            json.dumps(
                template.get("args", {}), ensure_ascii=False, sort_keys=True
            ),
        )
        for key, kind in KAIKKI_TEMPLATES.items()
        for template in data.get(key, [])
    )


def kaikki_etymology(data: dict[str, Any], languages: str) -> Etymology | None:
    """Return the etymology text, its links and source languages."""
    text = data.get("etymology_text") or "\n".join(
        texts(data.get("etymology_texts"))
    )
    links = tuple(
        Feature(item[0], item[1])
        for item in data.get("etymology_links", [])
        if isinstance(item, list) and len(item) == KAIKKI_LINK_PARTS
    )
    found = tuple(code for code in languages.split("|") if code)
    return Etymology(text, links, found) if text or links or found else None


def kaikki_relations(
    data: dict[str, Any], headword: str, lists: tuple[str, ...]
) -> tuple[Relation, ...]:
    """Return related words and phrases with direction and sense."""
    found = []
    for position, holder in enumerate((data, *data.get("senses", []))):
        for name in lists:
            relation, listed_first = KAIKKI_LISTS[name]
            for item in holder.get(name, []):
                if not isinstance(item, dict):
                    continue
                word = str(item.get("word") or "").strip()
                if not word:
                    continue
                sense = item.get("sense_index") or item.get("sense", "")
                if position and not sense:
                    sense = holder.get("sense_index") or str(position)
                if relation in KAIKKI_SYMMETRIC:
                    direction = "symmetric"
                else:
                    direction = "reverse" if listed_first else "forward"
                found.append(
                    Relation(
                        headword,
                        word,
                        relation,
                        source=name,
                        direction=direction,
                        sense=str(sense),
                        tags=(
                            *item.get("tags", ()),
                            *item.get("raw_tags", ()),
                        ),
                    )
                )
    return tuple(found)


def classify_form_relation(
    tags: set[str], src: str, *, inflected: bool
) -> tuple[str, str, str]:
    """Classify a Kaikki form into ``(relation, source, direction)``."""
    if inflected:
        label = (
            f"forms:{src}"
            if src
            else (
                "forms:comparative"
                if "comparative" in tags
                else "forms:superlative"
            )
        )
        return "inflection", label, "forward"
    if tags & KAIKKI_ASPECT_TAGS:
        return "aspect", "forms:aspect", "symmetric"
    for tag, label in KAIKKI_DERIVATION_TAGS:
        if tag in tags:
            return "derivation", label, "reverse"
    variant_label = "forms:alternative"
    if "abbreviation" in tags:
        variant_label = "forms:abbreviation"
    elif "canonical" in tags:
        variant_label = "forms:canonical"
    elif tags & KAIKKI_HISTORICAL_TAGS:
        variant_label = "forms:historical"
    elif tags & KAIKKI_REGIONAL_TAGS:
        variant_label = "forms:regional"
    return "variant", variant_label, "symmetric"


def kaikki_form_relation(
    title: str,
    form: dict[str, Any],
    default_source: str | None,
    *,
    inflected: bool,
) -> Relation:
    """Return the typed parent-to-form relation of a Kaikki form."""
    tags = form.get("tags", ())
    raw_tags = form.get("raw_tags", ())
    src = str(form.get("source") or default_source or "")
    relation, source_label, direction = classify_form_relation(
        set(tags), src, inflected=inflected
    )
    return Relation(
        title,
        str(form.get("form", "")).strip(),
        relation,
        source=source_label,
        direction=direction,
        sense=str(form.get("sense_index") or ""),
        tags=(*tags, *raw_tags),
    )


def kaikki_form_analysis(
    form: dict[str, Any],
    lemma: str,
    pos: str,
    text: str,
    default: str,
) -> Analysis:
    """Return the analysis of one form of an inflection table."""
    features = [Feature("tag", tag) for tag in form.get("tags", [])]
    for key in ("sense_index", "source"):
        value = form.get(key) or (default if key == "source" else "")
        if value:
            features.append(Feature(key, str(value)))
    return Analysis(
        lemma,
        pos=pos,
        features=tuple(features),
        qualifiers=tuple(form.get("raw_tags", ())),
        form=text,
    )


def parse_kaikki_forms(
    data: dict[str, Any],
    title: str,
    headword: str,
    form_source: str | None,
) -> ParsedForms:
    """Parse ``forms`` keeping table headers, order and relations."""
    word_forms: list[tuple[str, dict[str, Any], bool, Analysis, Relation]] = []
    phrase_analyses: list[Analysis] = []
    phrase_relations: list[Relation] = []
    table_templates: list[Template] = []
    state = InflectionTableState()
    raw_pos = data.get("pos", "")

    for form in data.get("forms", []):
        labels = form.get("tags", [])
        written = str(form.get("form", "")).strip()
        if not written:
            continue
        if KAIKKI_TABLE_META.intersection(labels):
            state.consume_meta(form, table_templates)
            continue
        if "romanization" in labels:
            phrase_analyses.append(
                kaikki_form_analysis(
                    form, "", raw_pos, written, form_source or ""
                )
            )
            continue
        src = form.get("source", form_source)
        inflected = (src in KAIKKI_INFLECTION) or bool(
            KAIKKI_INFLECTION_TAGS.intersection(labels)
        )
        table_feats = state.features_for(form)
        if not headword or not inflected:
            table_feats.append(Feature("parent", title))
        base_analysis = kaikki_form_analysis(
            form,
            headword if (inflected and headword) else "",
            raw_pos if inflected else "",
            written,
            form_source or "",
        )
        analysis = (
            base_analysis._replace(
                features=(*base_analysis.features, *table_feats)
            )
            if table_feats
            else base_analysis
        )
        relation = kaikki_form_relation(
            title, form, form_source, inflected=inflected
        )
        if word := single_word(written):
            word_forms.append((word, form, inflected, analysis, relation))
        else:
            phrase_analyses.append(analysis)
            phrase_relations.append(relation)

    state.flush(table_templates)
    return ParsedForms(
        word_forms, phrase_analyses, phrase_relations, tuple(table_templates)
    )


def kaikki_affix_info(
    data: dict[str, Any],
    title: str,
    kind: str,
    origin: str,
    form_source: str | None,
) -> AffixInfo:
    """Build ``AffixInfo`` for a Kaikki prefix, suffix or interfix."""
    variants: list[str] = []
    for form in data.get("forms", []):
        tags = form.get("tags", ())
        written = str(form.get("form", "")).strip()
        if written and "alternative" in tags and written not in variants:
            variants.append(written)
    for sense in data.get("senses", ()):
        for alt in words_of(sense.get("alt_of")):
            if alt not in variants:
                variants.append(alt)
    glosses = [
        gloss
        for sense in data.get("senses", ())
        for gloss in texts(sense.get("glosses"))
    ]
    meaning = "; ".join(dict.fromkeys(glosses))
    etym = data.get("etymology_text") or "\n".join(
        texts(data.get("etymology_texts"))
    )
    examples: list[str] = []
    for key in ("derived", "related"):
        for item in data.get(key, ()):
            if isinstance(item, dict):
                word = str(item.get("word") or "").strip()
                if word and word not in examples:
                    examples.append(word)
    edition = "en" if form_source is None else "pl"
    return AffixInfo(
        name=title,
        kind=kind,
        variants=tuple(variants),
        meaning_en=meaning if edition == "en" else "",
        meaning_pl=meaning if edition == "pl" else "",
        languages=tuple(code for code in origin.split("|") if code),
        etymology=etym,
        examples=tuple(examples),
        editions=(edition,),
    )
