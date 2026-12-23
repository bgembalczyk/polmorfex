"""Deterministic PDF-to-text/TSV extractors for local sources."""

import re
import shutil
import subprocess
from typing import TYPE_CHECKING

from polmorfex.sources.source_error import SourceError

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.sources.source_file import SourceFile
    from polmorfex.sources.source_manifest import SourceManifest

PAGE_NUMBER_LINE_RE = re.compile(r"[ \t]*[0-9]+[ \t]*\r?\n?")
KLAUZE_AUTHOR_HEADER_RE = re.compile(r"\d+\s+Małgorzata Klauze")
KLAUZE_TITLE_HEADER = (
    "Językowe sposoby kreowania nazw ras psów w socjolekcie miłośników…"
)
KLAUZE_FOOTNOTE_RE = re.compile(r"^\d+\s+[A-ZĄĆĘŁŃÓŚŹŻ]")
KLAUZE_DEHYPHEN_RE = re.compile(
    r"(?<!chow)([A-Za-ząćęłńóśźżĄĆĘŁŃÓŚŹŻ])-\n([a-ząćęłńóśźż])"
)
KLAUZE_GRABIAS_QUOTE_RE = re.compile(
    r"Jak pisze Stanisław Grabias,.*?\[Grabias 1978: 99\]\."
)
KLAUZE_GLOSS_RE = re.compile(
    r"([A-Za-ząćęłńóśźżĄĆĘŁŃÓŚŹŻ/]+):?\s*\u2018([^\u2019]+)\u2019"
)
KLAUZE_SZKOCISKO_RE = re.compile(
    r"(szkocisko), czyli pies rasy (terier szkocki)"
)
KLAUZE_SECTION_MARKERS: tuple[tuple[str, tuple[str, str]], ...] = (
    ("wykorzystywanym sufiksem jest -ek", ("sufiksacja", "-ek")),
    ("a) -ik:", ("sufiksacja", "-ik")),
    ("b) -uś:", ("sufiksacja", "-uś")),
    ("a) -ak:", ("sufiksacja", "-ak")),
    ("b) -iś:", ("sufiksacja", "-iś")),
    ("c) -nik:", ("sufiksacja", "-nik")),
    ("d) -cio:", ("sufiksacja", "-cio")),
    ("wyraz określający wygląd psa", ("sufiksacja od cechy wyglądu", "")),
    ("z sufiksami: -as:", ("sufiksacja", "-as")),
    ("-uch:", ("sufiksacja", "-uch")),
    ("-or:", ("sufiksacja", "-or")),
    ("-isko posłużył", ("sufiksacja", "-isko")),
    ("-ość,", ("sufiksacja", "-ość")),
    ("-owy:", ("sufiksacja", "-owy")),
    ("-owaty:", ("sufiksacja", "-owaty")),
    ("-asta", ("sufiksacja", "-asta")),
    ("nie brakuje skrótowców", ("skrótowiec", "")),
    ("dezintegracji w kreowaniu", ("dezintegracja", "")),
    ("wynikiem elipsy", ("elipsa", "")),
    ("z formantem zerowym", ("derywacja paradygmatyczna", "∅")),
    ("oraz z formantem -i", ("derywacja paradygmatyczna", "-i")),
    ("a) -ka,", ("nazwa suki", "-ka")),
    ("b) -unia,", ("nazwa suki", "-unia")),
    ("c) -yca,", ("nazwa suki", "-yca")),
)


def run_pdftotext(pdf_path: Path, *extra_args: str) -> str:
    """Run poppler's ``pdftotext`` on ``pdf_path`` and return UTF-8."""
    if not pdf_path.is_file():
        msg = f"Missing input PDF required for extraction: {pdf_path}"
        raise SourceError(msg)
    binary = shutil.which("pdftotext")
    if binary is None:
        msg = (
            "Required tool 'pdftotext' (poppler) was not found in PATH; "
            f"cannot extract {pdf_path}"
        )
        raise SourceError(msg)
    cmd = [binary, "-enc", "UTF-8", *extra_args, str(pdf_path), "-"]
    try:
        completed = subprocess.run(  # noqa: S603
            cmd,
            check=True,
            capture_output=True,
        )
    except subprocess.CalledProcessError as exc:
        detail = exc.stderr.decode("utf-8", errors="replace").strip()
        msg = f"pdftotext failed for {pdf_path}: {detail}"
        raise SourceError(msg) from exc
    return completed.stdout.decode("utf-8")


def _sibling_pdf(
    manifest: SourceManifest, downloads_dir: Path, filename: str
) -> Path:
    """Resolve a declared sibling PDF file of ``manifest``."""
    for candidate in manifest.files:
        if candidate.path == filename:
            return manifest.resolve_file(candidate, downloads_dir)
    msg = f"Manifest '{manifest.source_id}' does not declare '{filename}'"
    raise SourceError(msg)


def fetch_mtg_slownik_txt(
    manifest: SourceManifest,
    _item: SourceFile,
    downloads_dir: Path,
    destination: Path,
) -> None:
    """Extract ``slownik.txt`` from ``slownik.pdf`` without pages."""
    pdf_path = _sibling_pdf(manifest, downloads_dir, "slownik.pdf")
    raw_text = run_pdftotext(pdf_path, "-nopgbrk")
    filtered = "".join(
        line
        for line in raw_text.splitlines(keepends=True)
        if not PAGE_NUMBER_LINE_RE.fullmatch(line)
    )
    destination.write_text(filtered, encoding="utf-8")


def _clean_klauze_text(raw_text: str) -> str:
    """Strip headers, page digits, footnotes and soft hyphens."""
    kept: list[str] = []
    for line in raw_text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.isdigit():
            continue
        if KLAUZE_AUTHOR_HEADER_RE.fullmatch(stripped):
            continue
        if KLAUZE_TITLE_HEADER in stripped:
            continue
        if KLAUZE_FOOTNOTE_RE.match(stripped):
            continue
        kept.append(line)
    joined = KLAUZE_DEHYPHEN_RE.sub(r"\1\2", "\n".join(kept))
    return re.sub(r"\s+", " ", joined)


def _section_slice(text: str, start_marker: str, end_marker: str) -> str:
    """Slice ``text`` between two mandatory section headings."""
    try:
        start = text.index(start_marker)
        end = text.index(end_marker, start)
    except ValueError as exc:
        msg = (
            f"Unexpected structure in klauze_dog_names PDF: "
            f"missing '{start_marker}' or '{end_marker}'"
        )
        raise SourceError(msg) from exc
    return text[start:end]


def extract_klauze_rows(raw_text: str) -> list[tuple[str, str, str, str]]:
    """Parse informal dog breed names from Klauze's article text."""
    text = _clean_klauze_text(raw_text)
    sec2 = KLAUZE_GRABIAS_QUOTE_RE.sub(
        " ",
        _section_slice(
            text,
            "2. Neologizmy słowotwórcze",
            "3. Frazeologiczne neologizmy strukturalne",
        ),
    )
    sec4 = _section_slice(text, "4. Neologizmy semantyczne", "5. Podsumowanie")
    positions: list[tuple[int, tuple[str, str]]] = []
    for needle, meta in KLAUZE_SECTION_MARKERS:
        pos = sec2.find(needle)
        if pos < 0:
            msg = f"Missing marker '{needle}' in klauze_dog_names PDF"
            raise SourceError(msg)
        positions.append((pos, meta))
    positions.sort()

    rows: list[tuple[str, str, str, str]] = []
    for match in KLAUZE_GLOSS_RE.finditer(sec2):
        pos = match.start()
        kind, affix = next(
            meta
            for marker_pos, meta in reversed(positions)
            if marker_pos <= pos
        )
        gloss = match.group(2).strip()
        rows.extend(
            (part.strip(), gloss, kind, affix)
            for part in match.group(1).split("/")
        )

    for match in KLAUZE_GLOSS_RE.finditer(sec4):
        gloss = match.group(2).strip()
        rows.extend(
            (part.strip(), gloss, "neosemantyzacja", "")
            for part in match.group(1).split("/")
        )

    szkocisko = KLAUZE_SZKOCISKO_RE.search(sec2)
    if szkocisko is not None:
        rows.append(
            (szkocisko.group(1), szkocisko.group(2), "sufiksacja", "-isko")
        )
    return rows


def fetch_klauze_names_tsv(
    manifest: SourceManifest,
    _item: SourceFile,
    downloads_dir: Path,
    destination: Path,
) -> None:
    """Extract ``names.tsv`` deterministically from ``article.pdf``."""
    pdf_path = _sibling_pdf(manifest, downloads_dir, "article.pdf")
    raw_text = run_pdftotext(pdf_path, "-nopgbrk")
    rows = extract_klauze_rows(raw_text)
    if not rows:
        msg = f"No dog breed names extracted from {pdf_path}"
        raise SourceError(msg)
    lines = ["derivative\tgloss\ttype\taffix\n"]
    lines.extend(f"{d}\t{g}\t{t}\t{a}\n" for d, g, t, a in rows)
    destination.write_text("".join(lines), encoding="utf-8")
