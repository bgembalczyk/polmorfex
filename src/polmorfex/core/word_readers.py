"""Readers yielding each source's words and what it says of them."""

import html
import io
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from functools import partial
from typing import TYPE_CHECKING, NamedTuple

from polmorfex.core.readers import (
    SourceInput,
    _iter_tab_rows,
    declared_files,
    find_inputs,
    parse_korba,
    parse_korba_xml,
    parse_metamorphosis,
    parse_morphynet,
    parse_nkjp,
    parse_tab,
)
from polmorfex.core.source_flags import LEMMA_SOURCES, SourceFlag
from polmorfex.sources import find_manifest, resolve_file_path

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator
    from pathlib import Path


class Entry(NamedTuple):
    """One occurrence of a word; empty fields say nothing."""

    form: str
    lemma: str = ""
    pos: str = ""
    name_type: str = ""
    qualifiers: str = ""
    segmentation: str = ""
    affix: str = ""
    token: bool = False  # a running word of a corpus, counted


type Reader = Callable[[], Iterator[Entry]]

_UPOS = {
    "NOUN": "N",
    "PROPN": "N",
    "ADJ": "J",
    "ADV": "R",
    "VERB": "V",
    "AUX": "V",
}
_COMMON_NAME = "nazwa_pospolita"
_WFN_MEMBER = "polish-wfn-0.5/polish-wfn.tsv"


def _tab(lines: Iterable[str]) -> Iterator[Entry]:
    for parts in _iter_tab_rows(lines):
        form, lemma, tag, names, qualifiers = (
            *(part.strip() for part in parts),
            "",
            "",
            "",
        )[:5]
        yield Entry(
            form,
            lemma.split(":", 1)[0],
            tag,
            "" if names == _COMMON_NAME else names,
            qualifiers.replace(",", "|"),
        )


def _nkjp(lines: Iterable[str]) -> Iterator[Entry]:
    for line in lines:
        if not line:
            continue
        sentence = json.loads(line)
        for form, lemma, tag in zip(
            sentence["tokens"],
            sentence["lemmas"],
            sentence.get("tags") or [""] * len(sentence["tokens"]),
            strict=True,
        ):
            yield Entry(form, lemma.split(":", 1)[0], tag, token=True)


def _morphynet(lines: Iterable[str]) -> Iterator[Entry]:
    for line in lines:
        base, word, base_pos, word_pos, affix, affix_type = line.split("\t")
        yield Entry(base, base, base_pos)
        yield Entry(word, word, word_pos, affix=f"{affix}:{affix_type}")


def _metamorphosis(lines: Iterable[str]) -> Iterator[Entry]:
    for line in lines:
        form, lemmas, upos, segmentation, *_ = line.split("\t")
        for lemma in lemmas.split("|"):
            yield Entry(
                form,
                lemma,
                _UPOS.get(upos, ""),
                segmentation=segmentation.replace(" ", ""),
            )


_PARSERS: dict[
    Callable[..., object], Callable[[Iterable[str]], Iterator[Entry]]
] = {
    parse_tab: _tab,
    parse_nkjp: _nkjp,
    parse_morphynet: _morphynet,
    parse_metamorphosis: _metamorphosis,
}


def _read_source(source: SourceInput) -> Iterator[Entry]:
    if source.parser is not parse_korba:
        return source.parse_with(_PARSERS[source.parser])
    return _korba(source.path, source.members or ())


def _korba(path: Path, members: tuple[str, ...]) -> Iterator[Entry]:
    with zipfile.ZipFile(path) as archive:
        for member in members:
            for form, lemmas, _, tag in parse_korba_xml(archive.read(member)):
                yield Entry(form, lemmas[0], tag, token=True)


def _wfn(path: Path) -> Iterator[Entry]:
    with zipfile.ZipFile(path) as archive, archive.open(_WFN_MEMBER) as raw:
        for line in io.TextIOWrapper(raw, encoding="utf-8"):
            parts = line.rstrip("\r\n").split("\t")
            if len(parts) > 1:
                yield Entry(parts[1])


def _vulgarisms(paths: tuple[Path, ...]) -> Iterator[Entry]:
    for line in _text_lines(paths[0]):
        yield Entry(line.strip(), qualifiers="wulg.")


def _ccpl(paths: tuple[Path, ...]) -> Iterator[Entry]:
    """Read CCPL; a document found in both releases is counted once."""
    seen: set[str] = set()
    for path in paths:
        with zipfile.ZipFile(path) as archive:
            for member in archive.namelist():
                document = member.rsplit("/", 1)[-1]
                if (
                    not document.endswith(".ann.xml")
                    or document.startswith("._")
                    or document in seen
                ):
                    continue
                seen.add(document)
                yield from _ccl_document(archive.read(member))


def _ccl_document(xml: bytes) -> Iterator[Entry]:
    try:
        # Archive integrity is verified by SHA-256.
        root = ET.fromstring(xml)  # noqa: S314
    except ET.ParseError:
        # A few hand-edited documents are broken: keep their words.
        for orth in re.findall(r"<orth>([^<]*)</orth>", xml.decode()):
            yield Entry(html.unescape(orth), token=True)
    else:
        yield from map(_ccl_token, root.iter("tok"))


def _ccl_token(token: ET.Element) -> Entry:
    lex = token.find("lex[@disamb='1']")
    lex = token.find("lex") if lex is None else lex
    lemma = "" if lex is None else lex.findtext("base", "")
    tag = "" if lex is None else lex.findtext("ctag", "")
    return Entry(token.findtext("orth", ""), lemma, tag, token=True)


def _text_lines(path: Path) -> Iterator[str]:
    with path.open(encoding="utf-8") as handle:
        yield from handle


# Sources read only for the word list: the manifest files to read and
# their reader. A source without a manifest is left out.
_OTHER_SOURCES: dict[
    str, tuple[tuple[str, ...], Callable[[tuple[Path, ...]], Iterator[Entry]]]
] = {
    "ban_pl_vulgarisms": (("polish_vulgarisms.txt",), _vulgarisms),
    # The newer release first.
    "ccpl": (("CCPL_rev_2.zip", "ccpl-3.05.zip"), _ccpl),
}


def _other_inputs(
    sources_dir: Path, downloads_dir: Path
) -> Iterator[tuple[str, Reader]]:
    for source_id, (names, reader) in _OTHER_SOURCES.items():
        if not any(sources_dir.glob(f"*/{source_id}/SOURCE.yaml")):
            continue
        manifest = find_manifest(sources_dir, source_id)
        paths = {
            item.path: resolve_file_path(manifest, item, downloads_dir)
            for item in manifest.files
        }
        yield source_id, partial(reader, tuple(paths[name] for name in names))


def word_inputs(
    sources_dir: Path, downloads_dir: Path, workers: int
) -> list[tuple[str, Reader]]:
    """List ``(source_id, reader)`` pairs, one per parallel job."""
    inputs: list[tuple[str, Reader]] = [
        (source.source.source_id, partial(_read_source, source))
        for source in find_inputs(
            sources_dir, downloads_dir, workers, LEMMA_SOURCES
        )
    ]
    wfn = SourceFlag.POLISH_WFN.source_id
    manifest = find_manifest(sources_dir, wfn)
    (path,) = declared_files(manifest, downloads_dir, ".zip")
    inputs.append((wfn, partial(_wfn, path)))
    inputs.extend(_other_inputs(sources_dir, downloads_dir))
    return inputs
