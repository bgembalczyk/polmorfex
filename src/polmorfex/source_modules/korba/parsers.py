"""Line parsers of ``korba``."""

from typing import TYPE_CHECKING

from defusedxml import ElementTree as DefusedET

from polmorfex.core.constants import XML_ID
from polmorfex.readers.base import (
    InflectionMeta,
    Record,
    RichRecord,
    tag_pos_meta,
)
from polmorfex.readers.lexical.constants import TEI_NS

if TYPE_CHECKING:
    import xml.etree.ElementTree as ET
    from collections.abc import Iterable, Iterator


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
                    msd_id = sym.attrib.get(XML_ID)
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
    root = DefusedET.fromstring(xml_bytes)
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
