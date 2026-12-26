"""Functions of the Kaikki PL cleanup package."""

import json
import re
from typing import TYPE_CHECKING, cast

from polmorfex.core.io import (
    escape,
    json_text,
    read_tsv_batches_arrow,
    str_column,
    unescape,
)
from polmorfex.pipeline.etymology_cleanup import LINK_WITHOUT_LANGUAGE_REASON
from polmorfex.pipeline.pl_cleanup.constants import (
    ABBREVIATION_ONLY_REASON,
    AMBIGUOUS_LANGUAGE_REASON,
    ANCHOR_LANGUAGES,
    ANCHOR_NAME_RE,
    BAD_GLOSS_END,
    BAD_GLOSS_START_RE,
    CITATION_SUFFIX,
    DERIVED_TEXT,
    ETYMOLOGY_REFERENCE_REASON,
    FORM_NOTE_RES,
    FORM_QUALIFIER_RE,
    GREEK_RE,
    LANGUAGE_MISMATCH_REASON,
    LINK_WITH_OTHER_LANGUAGE_REASON,
    LINK_WITH_TARGET_PAGE_REASON,
    MALFORMED_ETYMOLOGY_REASON,
    MALFORMED_FORM_REASON,
    MALFORMED_GLOSS_REASON,
    MIN_SPLIT_PARTS,
    OTHER_SENSE_REASON,
    PL_ETYMOLOGY_COLUMNS,
    PL_ETYMOLOGY_LINK_COLUMNS,
    PL_ETYMOLOGY_LINK_DEFAULT_LANG,
    QUAL_PREFIX_RE,
    QUALIFIER_TAGS,
    SAFE_SLASH_RE,
    SELF_REFERENCE_REASON,
)
from polmorfex.pipeline.pl_cleanup.pl_deferred import PlDeferred
from polmorfex.pipeline.pl_cleanup.pl_form_cleanup_stats import (
    PlFormCleanupStats,
)
from polmorfex.pipeline.pl_compaction import split_gloss_label
from polmorfex.pipeline.sense_coverage import covers, decode_sense
from polmorfex.pipeline.text_cleanup import ZERO_WIDTH_RE

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping
    from pathlib import Path


def _strip_qualifier(text: str) -> tuple[str, str]:
    """Extract an unambiguous qualifier tag from a variant string."""
    match = QUAL_PREFIX_RE.match(text)
    if match is None:
        return text, ""
    qual = f"{match.group('qual')}."
    return match.group("rest").strip(), QUALIFIER_TAGS[qual]


def _split_form_value(
    form: str, stats: PlFormCleanupStats
) -> list[tuple[str, str]]:
    """Return ``[(cleaned_form, extra_tag), ...]`` for one form."""
    form, invisible = ZERO_WIDTH_RE.subn("", form)
    stats.zero_width_stripped += bool(invisible)
    if CITATION_SUFFIX in form:
        form = form.replace(CITATION_SUFFIX, "")
        stats.citation_stripped += 1
    if "\n" in form:
        raw_parts = [seg.strip().rstrip(",") for seg in form.split("\n")]
        parts = [seg for seg in raw_parts if seg]
        if len(parts) >= MIN_SPLIT_PARTS:
            stats.newline_split += 1
            return [_strip_qualifier(seg) for seg in parts]
    if " / " in form and SAFE_SLASH_RE.match(form.strip()):
        parts = [seg.strip() for seg in form.split(" / ") if seg.strip()]
        if len(parts) >= MIN_SPLIT_PARTS:
            stats.slash_split += 1
            return [_strip_qualifier(seg) for seg in parts]
    return [(form, "")]


def _append_variant_tags(
    tags: object, extra_tag: str, stats: PlFormCleanupStats
) -> object:
    """Return tag list with ``extra_tag`` added when absent."""
    if not extra_tag:
        return tags
    stats.qualifier_tagged += 1
    base = list(tags) if isinstance(tags, list) else []
    if extra_tag not in base:
        base.append(extra_tag)
    return base


def clean_pl_forms_row(
    row: Mapping[str, str],
) -> tuple[dict[str, str], PlFormCleanupStats]:
    """Clean invisible characters, citations and variant forms."""
    stats = PlFormCleanupStats()
    forms_raw = row.get("forms.form", "")
    if not forms_raw:
        return dict(row), stats
    forms = cast("list[object]", json.loads(forms_raw))
    tags_raw = row.get("forms.tags", "")
    si_raw = row.get("forms.sense_index", "")
    tags_list = (
        cast("list[object]", json.loads(tags_raw))
        if tags_raw
        else [None] * len(forms)
    )
    si_list = (
        cast("list[object]", json.loads(si_raw))
        if si_raw
        else [None] * len(forms)
    )
    if not (len(forms) == len(tags_list) == len(si_list)):
        msg = "Unsynchronized list lengths in forms.*"
        raise ValueError(msg)

    out_forms: list[object] = []
    out_tags: list[object] = []
    out_si: list[object] = []
    changed = False
    for fm, tgs, si in zip(forms, tags_list, si_list, strict=True):
        variants = (
            _split_form_value(fm, stats) if isinstance(fm, str) else [(fm, "")]
        )
        if variants == [(fm, "")]:
            out_forms.append(fm)
            out_tags.append(tgs)
            out_si.append(si)
            continue
        changed = True
        stats.added_entries += len(variants) - 1
        for text, extra_tag in variants:
            out_forms.append(text)
            out_si.append(si)
            out_tags.append(_append_variant_tags(tgs, extra_tag, stats))

    if not changed:
        return dict(row), stats
    updated = dict(row)
    updated["forms.form"] = json_text(out_forms)
    if tags_raw:
        updated["forms.tags"] = json_text(out_tags)
    if si_raw:
        updated["forms.sense_index"] = json_text(out_si)
    return updated, stats


def _is_malformed_form(form: str, headword: str) -> bool:
    """Tell whether a form is visibly broken for ``headword``."""
    return (
        ("/" in form and "/" not in headword)
        or "(" in form
        or ")" in form
        or form.startswith("+")
        or ("," in form and "," not in headword)
        or form == "nie"
        or (
            FORM_QUALIFIER_RE.search(form) is not None
            and FORM_QUALIFIER_RE.search(headword) is None
        )
        or any(
            note.search(form) and not note.search(headword)
            for note in FORM_NOTE_RES
        )
    )


def split_malformed_forms(
    row: Mapping[str, str],
) -> tuple[dict[str, str], list[PlDeferred]]:
    """Move broken forms and forms of another sense out of ``row``."""
    if not row.get("forms.form", ""):
        return dict(row), []
    columns = ("forms.form", "forms.tags", "forms.sense_index")
    lists: dict[str, list[object]] = {
        col: json.loads(row[col]) for col in columns if row.get(col, "")
    }
    forms = lists["forms.form"]
    headword = str(json.loads(row.get("word", "") or '""'))
    row_sense = decode_sense(row.get("senses.sense_index", ""))
    senses = lists.get("forms.sense_index", [None] * len(forms))
    mixed = bool(row_sense) and len({str(s) for s in senses}) > 1
    tags = lists.get("forms.tags", [None] * len(forms))
    kept: list[int] = []
    deferred: list[PlDeferred] = []
    for idx, (form, tag, sense) in enumerate(
        zip(forms, tags, senses, strict=True)
    ):
        if isinstance(form, str) and _is_malformed_form(form, headword):
            reason, column = MALFORMED_FORM_REASON, "forms.form"
        elif (
            mixed
            and isinstance(sense, str)
            and covers(sense, row_sense) is False
        ):
            reason, column = OTHER_SENSE_REASON, "forms.sense_index"
        else:
            reason = column = ""
        if reason:
            deferred.append(
                PlDeferred("forms", (form, tag, sense), reason, column)
            )
        else:
            kept.append(idx)
    updated = dict(row)
    if deferred:
        for col, values in lists.items():
            updated[col] = json_text([values[i] for i in kept]) if kept else ""
    return updated, deferred


def split_malformed_gloss(
    row: Mapping[str, str],
) -> tuple[dict[str, str], list[PlDeferred]]:
    """Move a broken or citation-marked gloss out of ``row``."""
    cell = row.get("senses.glosses", "")
    gloss = json.loads(cell) if cell else None
    if not isinstance(gloss, str) or not (
        gloss.endswith(BAD_GLOSS_END)
        or "^(" in gloss
        or BAD_GLOSS_START_RE.match(split_gloss_label(gloss)[1])
    ):
        return dict(row), []
    item = PlDeferred(
        "glosses",
        (gloss, decode_sense(row.get("senses.sense_index", ""))),
        MALFORMED_GLOSS_REASON,
        "senses.glosses",
    )
    return {**row, "senses.glosses": ""}, [item]


def _link_reason(
    display: str, target: str, headword: str, *, listed: bool
) -> str:
    """Return why an etymology link is deferred, or an empty string.

    A broken link first, then the ``listed`` conditions: a page other
    than the displayed text, and a language other than Polish.
    """
    if "#" not in target:
        return LINK_WITHOUT_LANGUAGE_REASON
    page, lang = split_link_target(target)
    if lang is None:
        return AMBIGUOUS_LANGUAGE_REASON
    if not lang:
        if GREEK_RE.search(page):
            return LANGUAGE_MISMATCH_REASON
        if page == headword:
            return SELF_REFERENCE_REASON
    return _listed_link_reason(display, page, lang) if listed else ""


def _listed_link_reason(display: str, page: str, lang: str) -> str:
    """Return the listed condition which a sound link meets."""
    if page != display:
        return LINK_WITH_TARGET_PAGE_REASON
    return LINK_WITH_OTHER_LANGUAGE_REASON if lang else ""


def split_pl_links(
    cell: str, headword: str = "", *, listed: bool = False
) -> tuple[str, list[PlDeferred]]:
    """Move broken links of ``headword`` out of ``cell``."""
    if not cell:
        return cell, []
    kept: list[list[str]] = []
    deferred: list[PlDeferred] = []
    for display, target in cast("list[list[str]]", json.loads(cell)):
        if reason := _link_reason(display, target, headword, listed=listed):
            deferred.append(
                PlDeferred(
                    "etymology_links",
                    (display, target),
                    reason,
                    "etymology_links",
                )
            )
        else:
            kept.append([display, target])
    if not deferred:
        return cell, []
    return (json_text(kept) if kept else ""), deferred


def _etymology_reason(text: str) -> str:
    """Return why an etymology text is broken, or an empty string."""
    if re.fullmatch(r"[\w-]+\.", text):
        return ABBREVIATION_ONLY_REASON
    if re.search(r"(?s)zobacz też.*Indeks:", text):
        return ETYMOLOGY_REFERENCE_REASON
    if (
        not re.search(r"[^\W\d_]", text)
        or text.startswith(("<", ",", ":"))
        or text.endswith("<")
        or "()" in text
        or "[[" in text
        or re.search(r"[^\W\d_]\|[^\W\d_]", text)
    ):
        return MALFORMED_ETYMOLOGY_REASON
    return ""


def split_malformed_etymology(
    cell: str,
) -> tuple[str, list[PlDeferred]]:
    """Move an empty or broken etymology text out of ``cell``."""
    text = json.loads(cell) if cell else None
    if not isinstance(text, str) or not (reason := _etymology_reason(text)):
        return cell, []
    return "", [PlDeferred("etymology", (text,), reason, "etymology_texts")]


def derived_text_summary() -> dict[str, str]:
    """Return the rule restoring the left out etymology texts."""
    return dict(DERIVED_TEXT)


def derive_etymology_text(displays: list[str], rule: Mapping[str, str]) -> str:
    """Return the text which the ``displays`` of the links make."""
    return rule["prefix"] + rule["separator"].join(displays)


def is_derived_text(cell: str, links: list[tuple[str, str, str]]) -> bool:
    """Tell whether the encoded ``links`` restore the text ``cell``."""
    return (
        bool(cell and links)
        and not any(lang for _, _, lang in links)
        and json.loads(cell)
        == derive_etymology_text(
            [json.loads(display) for display, _, _ in links], DERIVED_TEXT
        )
    )


def _anchor_language(anchor: str) -> str | None:
    """Return the language of an unusual anchor, if it names one."""
    if anchor in ANCHOR_LANGUAGES:
        lang = ANCHOR_LANGUAGES[anchor]
    elif found := ANCHOR_NAME_RE.search(anchor.replace("_", " ")):
        lang = found[1]
    else:
        return None
    return "" if lang == PL_ETYMOLOGY_LINK_DEFAULT_LANG else lang


def split_link_target(target: str) -> tuple[str, str | None]:
    """Split a ``page#anchor`` target into ``(page, lang)``.

    ``lang`` is empty for the Polish anchor and ``None`` if the anchor
    names no single language. An unusual anchor is not kept.
    """
    page, _, anchor = target.partition("#")
    if anchor == f"{page} ({PL_ETYMOLOGY_LINK_DEFAULT_LANG})":
        return page, ""
    prefix = f"{page} ("
    if anchor.startswith(prefix) and anchor.endswith(")"):
        lang = anchor[len(prefix) : -1]
        if lang and not lang.startswith("#"):
            return page, lang
    return page.rstrip(), _anchor_language(anchor)


def join_link_target(page: str, lang: str) -> str:
    """Rebuild the target that ``split_link_target`` split."""
    return f"{page}#{page} ({lang or PL_ETYMOLOGY_LINK_DEFAULT_LANG})"


def encode_pl_etymology_links(cell: str) -> list[tuple[str, str, str]]:
    """Encode ``etymology_links`` into ``(display, page, lang)``."""
    if not cell or cell == "[]":
        return []
    items = json.loads(cell)
    if not isinstance(items, list):
        msg = f"Expected JSON list for etymology_links, got {cell!r}"
        raise TypeError(msg)
    rows: list[tuple[str, str, str]] = []
    for item in items:
        if (
            not isinstance(item, list)
            or len(item) != MIN_SPLIT_PARTS
            or not all(isinstance(x, str) for x in item)
        ):
            msg = f"Unexpected etymology_links item: {item!r}"
            raise ValueError(msg)
        display, target = item
        page, lang = split_link_target(target)
        if "#" not in target or lang is None or (not page and display):
            msg = f"Unsupported etymology_links target: {item!r}"
            raise ValueError(msg)
        rows.append(
            (
                json_text(display),
                "" if page == display else escape(page),
                escape(lang),
            )
        )
    return rows


def iter_pl_etymology_texts(path: Path) -> Iterator[tuple[int, str]]:
    """Stream ``(record_row, text_json)`` from ``etymology.tsv``."""
    for batch in read_tsv_batches_arrow(path, list(PL_ETYMOLOGY_COLUMNS)):
        rows = str_column(batch, "record_row")
        texts = str_column(batch, "text")
        for r_s, t_s in zip(rows, texts, strict=True):
            yield int(r_s), t_s


def iter_pl_etymology_links(
    path: Path, dropped: Mapping[str, str] | None
) -> Iterator[tuple[int, list[list[str]]]]:
    """Stream ``(record_row, [[display, target], ...])`` entries."""
    current_row: int | None = None
    items: list[list[str]] = []
    for batch in read_tsv_batches_arrow(
        path, list(PL_ETYMOLOGY_LINK_COLUMNS), dropped
    ):
        columns = [
            str_column(batch, name) for name in PL_ETYMOLOGY_LINK_COLUMNS
        ]
        for r_s, d_s, p_s, l_s in zip(*columns, strict=True):
            r_num = int(r_s)
            if current_row is not None and r_num != current_row:
                yield current_row, items
                items = []
            current_row = r_num
            display = str(json.loads(d_s))
            page = unescape(p_s) if p_s else display
            items.append([display, join_link_target(page, unescape(l_s))])
    if current_row is not None:
        yield current_row, items
