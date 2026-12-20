"""Parsers for the lexical source formats."""

import json
import xml.etree.ElementTree as ET
from typing import TYPE_CHECKING

from polmorfex.readers.base import (
    TAB_TAG_COL,
    InflectionMeta,
    Parser,
    Record,
    RichRecord,
    iter_tab_rows,
    tab_meta,
    tag_pos_meta,
)
from polmorfex.readers.lexical.constants import TEI_NS, UPOS, XML_ID_ATTR

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator


def parse_morphynet(lines_iter: Iterable[str]) -> Iterator[Record]:
    """Parse derivations; both words of a row count as lemmas."""
    for line in lines_iter:
        parts = line.split("\t")
        yield "", [parts[0], parts[1]]


def parse_metamorphosis(lines_iter: Iterable[str]) -> Iterator[Record]:
    """Parse UniSegments rows; lemmas are separated by ``|``."""
    for line in lines_iter:
        parts = line.split("\t")
        yield parts[0], parts[1].split("|")


def unisegments_pos(upos: str, count: int) -> list[str]:
    """Return the coarse POS of each of ``count`` lemmas of a form.

    UniSegments lists one UPOS per lemma (``VERB|AUX|AUX``). A single
    UPOS covers every lemma; any other number of them is ambiguous, so
    no lemma gets a POS.
    """
    tags = [UPOS.get(item, "") for item in upos.split("|")]
    if len(tags) == 1:
        return tags * count
    return tags if len(tags) == count else [""] * count


def parse_metamorphosis_rich(
    lines_iter: Iterable[str],
) -> Iterator[RichRecord]:
    """Parse UniSegments rows with non-brev flag and empty tag."""
    flag = int(InflectionMeta.HAS_NON_BREV)
    for form, lemmas in parse_metamorphosis(lines_iter):
        yield form, lemmas, flag, ""


def parse_tab(lines_iter: Iterable[str]) -> Iterator[Record]:
    """Parse a Morfeusz dictionary, skipping comments and copyright."""
    for parts in iter_tab_rows(lines_iter):
        yield parts[0], [parts[1].split(":", 1)[0]]


def parse_tab_annotated(
    lines_iter: Iterable[str],
) -> Iterator[tuple[str, list[str], int]]:
    """Parse Morfeusz rows with POS and proper-name metadata flags."""
    for form, lemmas, meta, _ in parse_tab_rich(lines_iter):
        yield form, lemmas, meta


def parse_tab_rich(lines_iter: Iterable[str]) -> Iterator[RichRecord]:
    """Parse Morfeusz rows with metadata flags and raw tag."""
    for parts in iter_tab_rows(lines_iter):
        tag = parts[TAB_TAG_COL].strip() if len(parts) > TAB_TAG_COL else ""
        yield parts[0], [parts[1].split(":", 1)[0]], tab_meta(parts), tag


def parse_nkjp(lines_iter: Iterable[str]) -> Iterator[Record]:
    """Parse NKJP1M JSON lines, one sentence per line."""
    for line in lines_iter:
        if not line:
            continue
        sentence = json.loads(line)
        for token, lemma in zip(
            sentence["tokens"], sentence["lemmas"], strict=True
        ):
            yield token, [lemma.split(":", 1)[0]]


def parse_nkjp_rich(lines_iter: Iterable[str]) -> Iterator[RichRecord]:
    """Parse NKJP1M JSON lines with metadata flags and raw tag."""
    for line in lines_iter:
        if not line:
            continue
        sentence = json.loads(line)
        tags = sentence.get("tags") or sentence.get("poses")
        toks = sentence["tokens"]
        lemmas = sentence["lemmas"]
        if tags is None:
            for token, lemma in zip(toks, lemmas, strict=True):
                yield (
                    token,
                    [lemma.split(":", 1)[0]],
                    int(InflectionMeta.NONE),
                    "",
                )
        else:
            for token, lemma, tag in zip(toks, lemmas, tags, strict=True):
                yield (
                    token,
                    [lemma.split(":", 1)[0]],
                    int(tag_pos_meta(tag)),
                    tag,
                )


def collect_korba_msds(
    interps_elem: ET.Element,
) -> dict[str, tuple[str, str, str]]:
    """Map KORBA MSD symbol ids to ``(base, ctag, msd)`` tuples."""
    msds: dict[str, tuple[str, str, str]] = {}
    for lex in interps_elem:
        base = ""
        ctag = ""
        for field in lex:
            fname = field.attrib.get("name")
            if fname == "base":
                elem = field.find(f"{TEI_NS}string")
                if elem is not None and elem.text:
                    base = elem.text
            elif fname == "ctag":
                sym = field.find(f"{TEI_NS}symbol")
                if sym is not None:
                    ctag = sym.attrib.get("value", "")
            elif fname == "msd":
                for sym in field.iter(f"{TEI_NS}symbol"):
                    msd_id = sym.attrib.get(XML_ID_ATTR)
                    if msd_id:
                        msds[msd_id] = (
                            base,
                            ctag,
                            sym.attrib.get("value", ""),
                        )
    return msds


def parse_korba_disamb(disamb_elem: ET.Element) -> tuple[str | None, str]:
    """Read the disambiguated MSD id and interpretation string."""
    choice_id: str | None = None
    interp = ""
    report = disamb_elem.find(f"{TEI_NS}fs")
    if report is None:
        return None, ""
    for field in report:
        fname = field.attrib.get("name")
        if fname == "choice":
            fval = field.attrib.get("fVal", "")
            if fval.startswith("#"):
                choice_id = fval[1:]
        elif fname == "interpretation":
            elem = field.find(f"{TEI_NS}string")
            if elem is not None and elem.text:
                interp = elem.text
    return choice_id, interp


def korba_segment_record(seg: ET.Element) -> RichRecord | None:
    """Parse one KORBA TEI ``<seg>`` element into a ``RichRecord``."""
    fs = seg.find(f"{TEI_NS}fs")
    if fs is None:
        return None
    orth = ""
    msds: dict[str, tuple[str, str, str]] = {}
    choice_id: str | None = None
    interp = ""
    for field in fs:
        fname = field.attrib.get("name")
        if fname == "orth":
            elem = field.find(f"{TEI_NS}string")
            if elem is not None and elem.text:
                orth = elem.text
        elif fname == "interps":
            msds = collect_korba_msds(field)
        elif fname == "disamb":
            choice_id, interp = parse_korba_disamb(field)
    if choice_id and choice_id in msds:
        base, ctag, msd = msds[choice_id]
        tag = f"{ctag}:{msd}" if msd else ctag
    elif interp:
        parts = interp.split(":")
        base = parts[0]
        tag = ":".join(parts[1:])
    else:
        return None
    lemma = base.split(":", 1)[0]
    meta = int(tag_pos_meta(tag) | InflectionMeta.HAS_QUAL_ARCHAIC)
    return orth, [lemma], meta, tag


def parse_korba_xml(xml_bytes: bytes) -> Iterator[RichRecord]:
    """Parse one KORBA TEI ``ann_morphosyntax.xml`` document."""
    # Archive integrity is verified by SHA-256 before reading.
    root = ET.fromstring(xml_bytes)  # noqa: S314
    for seg in root.iter(f"{TEI_NS}seg"):
        record = korba_segment_record(seg)
        if record is not None:
            yield record


def parse_korba(lines_iter: Iterable[str]) -> Iterator[Record]:
    """Parse one KORBA TEI XML stream into plain ``(form, lemmas)``."""
    payload = "\n".join(lines_iter).encode("utf-8")
    for form, lemmas, _, _ in parse_korba_xml(payload):
        yield form, lemmas


def parse_korba_rich(lines_iter: Iterable[str]) -> Iterator[RichRecord]:
    """Parse one KORBA TEI XML stream with archaic metadata and tag."""
    payload = "\n".join(lines_iter).encode("utf-8")
    yield from parse_korba_xml(payload)


RICH_PARSERS: dict[Parser, Callable[[Iterable[str]], Iterator[RichRecord]]] = {
    parse_tab: parse_tab_rich,
    parse_nkjp: parse_nkjp_rich,
    parse_metamorphosis: parse_metamorphosis_rich,
    parse_korba: parse_korba_rich,
}
