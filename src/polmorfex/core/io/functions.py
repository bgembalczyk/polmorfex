"""Reading and writing helpers for stage TSV and YAML files."""

import hashlib
from typing import TYPE_CHECKING, TextIO, cast

import pyarrow as pa
import pyarrow.csv as pacsv
import pyarrow.parquet as pq
import yaml

from polmorfex.core.constants import EMPTY_CELL
from polmorfex.core.functions import split_tsv_line
from polmorfex.core.io.constants import (
    LEMMA_INDEX_SCHEMA,
    RUN_MANIFEST_FILENAME,
    SAMPLE_PREFIX,
)
from polmorfex.core.io.table_info import TableInfo
from polmorfex.core.io.types import YAML_DUMPER, YamlValue
from polmorfex.core.paths import LEMMA_INDEX_FILENAME, SUMMARY_FILENAME
from polmorfex.core.source_flags import (
    ALL_SOURCES,
    LEMMA_SOURCES,
    mask_from_csv,
)
from polmorfex.sources import compute_sha256

if TYPE_CHECKING:
    from collections.abc import (
        Callable,
        Iterable,
        Iterator,
        Mapping,
        Sequence,
    )
    from contextlib import ExitStack
    from pathlib import Path


def thinning_hash(key: str) -> int:
    """Return the stable hash that orders rows when a sample is cut."""
    digest = hashlib.blake2b(
        key.lower().encode("utf-8"),
        digest_size=8,
        person=b"sample-thin",
    ).digest()
    return int.from_bytes(digest, "big")


def sample_path_of(path: Path) -> Path:
    """Return the path of the public sample kept beside ``path``."""
    return path.with_name(f"{SAMPLE_PREFIX}{path.name}")


def manifest_sha256(path: Path) -> str:
    """Return SHA-256 of ``path`` from manifest, or hash it."""
    for root in (path.parent, path.parent.parent):
        manifest = root / RUN_MANIFEST_FILENAME
        if not manifest.is_file():
            continue
        try:
            data = load_yaml(manifest.read_text(encoding="utf-8"))
        except OSError, yaml.YAMLError:
            continue
        if isinstance(data, dict):
            outputs = data.get("outputs")
            rel = path.relative_to(root).as_posix()
            if isinstance(outputs, dict) and isinstance(
                digest := outputs.get(rel), str
            ):
                return digest
    return compute_sha256(path)


def table_info(path: Path, rows: int) -> TableInfo:
    """Describe the already written table at ``path``."""
    return TableInfo.from_file(path, rows)


def prepare_output_dir(output_dir: Path) -> Path:
    """Prepare the private stage output and return its summary path.

    The public stage wrapper publishes the directory after completion.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    summary_path = output_dir / SUMMARY_FILENAME
    summary_path.unlink(missing_ok=True)
    sample_path_of(summary_path).unlink(missing_ok=True)
    return summary_path


def load_yaml(text: str | bytes) -> YamlValue:
    """Parse ``text`` using LibYAML ``CSafeLoader`` when available."""
    if hasattr(yaml, "CSafeLoader"):
        return cast("YamlValue", yaml.load(text, Loader=yaml.CSafeLoader))
    return cast("YamlValue", yaml.safe_load(text))


def dump_yaml(data: object) -> str:
    """Serialize ``data`` with LibYAML ``CSafeDumper`` if available."""
    return yaml.dump(
        data,
        Dumper=YAML_DUMPER,
        sort_keys=False,
        allow_unicode=True,
    )


def write_yaml(path: Path, data: Mapping[str, object]) -> None:
    """Write ``data`` to ``path`` as a YAML file."""
    path.write_text(dump_yaml(dict(data)), encoding="utf-8")


def write_summary_yaml(
    summary_path: Path,
    summary: Mapping[str, object],
    public_keys: tuple[str, ...] = (),
) -> None:
    """Write ``summary`` as a ``SUMMARY.yaml``."""
    write_yaml(summary_path, dict(summary))
    samples: dict[str, object] = {}

    def collect(value: object) -> None:
        if isinstance(value, dict):
            for key, child in value.items():
                if key == "sample_file" and isinstance(child, dict):
                    samples[child["path"]] = child
                else:
                    collect(child)
        elif isinstance(value, list):
            for child in value:
                collect(child)

    collect(dict(summary))
    sample = {
        "stage": summary["stage"],
        **{key: summary[key] for key in public_keys},
        "tables": dict(sorted(samples.items())),
    }
    write_yaml(sample_path_of(summary_path), sample)


def read_tsv_header(path: Path) -> list[str]:
    """Return the column names of a TSV file."""
    with path.open("r", encoding="utf-8") as handle:
        return split_tsv_line(handle.readline())


def _arrow_tsv_options(
    tsv_path: Path,
    names: Sequence[str],
) -> tuple[pacsv.ParseOptions, pacsv.ConvertOptions]:
    """Validate TSV header and return Arrow CSV reader options."""
    header = read_tsv_header(tsv_path)
    missing = [name for name in names if name not in header]
    if missing:
        msg = f"{tsv_path} lacks columns: {', '.join(missing)}"
        raise ValueError(msg)
    unique_names = list(dict.fromkeys(names))
    parse_opts = pacsv.ParseOptions(
        delimiter="\t",
        quote_char=False,
        double_quote=False,
    )
    convert_opts = pacsv.ConvertOptions(
        include_columns=unique_names,
        column_types=dict.fromkeys(unique_names, pa.string()),
        strings_can_be_null=False,
        null_values=[],
    )
    return parse_opts, convert_opts


def read_tsv_batches_arrow(
    tsv_path: Path,
    names: Sequence[str],
) -> Iterator[pa.RecordBatch]:
    """Stream selected TSV columns as Arrow ``RecordBatch``es."""
    parse_opts, convert_opts = _arrow_tsv_options(tsv_path, names)
    read_opts = pacsv.ReadOptions(
        use_threads=False,
        block_size=4 * 1024 * 1024,
    )
    try:
        with pacsv.open_csv(
            tsv_path,
            read_options=read_opts,
            parse_options=parse_opts,
            convert_options=convert_opts,
        ) as reader:
            yield from reader
    except pa.ArrowInvalid as exc:
        msg = f"Malformed row in {tsv_path}: {exc}"
        raise ValueError(msg) from exc


def read_columns(
    tsv_path: Path,
    names: Sequence[str],
) -> Iterator[tuple[str, ...]]:
    """Yield the requested columns of each row, found by header name."""
    for batch in read_tsv_batches_arrow(tsv_path, names):
        cols = [
            cast("list[str]", batch.column(name).to_pylist()) for name in names
        ]
        yield from zip(*cols, strict=True)


def read_tsv_columns_arrow(
    tsv_path: Path,
    names: Sequence[str],
) -> pa.Table:
    """Read selected TSV columns as a PyArrow table of UTF-8 strings."""
    parse_opts, convert_opts = _arrow_tsv_options(tsv_path, names)
    try:
        return pacsv.read_csv(
            tsv_path,
            read_options=pacsv.ReadOptions(
                use_threads=True,
                block_size=4 * 1024 * 1024,
            ),
            parse_options=parse_opts,
            convert_options=convert_opts,
        )
    except pa.ArrowInvalid as exc:
        msg = f"Malformed row in {tsv_path}: {exc}"
        raise ValueError(msg) from exc


def read_column_set(tsv_path: Path, column: str) -> set[str]:
    """Return the distinct values of one column."""
    table = read_tsv_columns_arrow(tsv_path, (column,))
    return set(cast("list[str]", table.column(column).to_pylist()))


def str_column(batch: pa.RecordBatch | pa.Table, name: str) -> list[str]:
    """Return one column of ``batch`` as a list of strings."""
    return cast("list[str]", batch.column(name).to_pylist())


def bool_column(batch: pa.RecordBatch | pa.Table, name: str) -> list[bool]:
    """Return one column of ``batch`` as a list of booleans."""
    return cast("list[bool]", batch.column(name).to_pylist())


def int_column(batch: pa.RecordBatch | pa.Table, name: str) -> list[int]:
    """Return one column of ``batch`` as a list of integers."""
    return cast("list[int]", batch.column(name).to_pylist())


def require_order[T](
    items: Iterable[T],
    key: Callable[[T], tuple[str, ...]],
    label: str,
    *,
    unique: bool = True,
) -> Iterator[T]:
    """Yield ``items``, which must be sorted by ``key``.

    A join of sorted streams silently loses rows if one of them is not
    sorted, so a row that does not follow its predecessor (or repeats
    it, if ``unique``) stops the stage with its number.
    """
    previous: tuple[str, ...] | None = None
    for number, item in enumerate(items, start=1):
        current = key(item)
        if previous is not None and (
            current < previous or (unique and current == previous)
        ):
            kind = "not sorted" if current < previous else "repeated"
            msg = (
                f"{label}: row {number} {current!r} is {kind} "
                f"(after {previous!r})"
            )
            raise ValueError(msg)
        previous = current
        yield item


def read_key_value_map(
    tsv_path: Path, key_column: str, value_column: str
) -> dict[str, str]:
    """Map one column of a TSV file to another."""
    table = read_tsv_columns_arrow(tsv_path, (key_column, value_column))
    keys = cast("list[str]", table.column(key_column).to_pylist())
    values = cast("list[str]", table.column(value_column).to_pylist())
    return dict(zip(keys, values, strict=True))


def write_lemma_index(
    path: Path,
    rows: Sequence[tuple[str, int, str]],
) -> int:
    """Write the accepted lemma index as a Zstd Parquet file."""
    lemmas = [row[0] for row in rows]
    masks = [row[1] for row in rows]
    homonyms = [row[2] for row in rows]
    table = pa.table(
        {
            "lemma": pa.array(lemmas, type=pa.string()),
            "lemma_mask": pa.array(masks, type=pa.int64()),
            "homonyms": pa.array(homonyms, type=pa.string()),
        },
        schema=LEMMA_INDEX_SCHEMA,
    )
    pq.write_table(table, path, compression="zstd")
    return len(rows)


def read_lemma_index(path: Path) -> dict[str, int]:
    """Load accepted lemma masks from ``lemma_index.parquet``."""
    table = pq.read_table(path, columns=["lemma", "lemma_mask"])
    lemmas = cast("list[str]", table.column("lemma").to_pylist())
    masks = cast("list[int]", table.column("lemma_mask").to_pylist())
    return dict(zip(lemmas, masks, strict=True))


def read_lemma_homonyms(path: Path) -> dict[str, tuple[str, ...]]:
    """Load homonym marks of accepted lemmas from the index."""
    table = pq.read_table(path, columns=["lemma", "homonyms"])
    lemmas = cast("list[str]", table.column("lemma").to_pylist())
    homonyms = cast("list[str]", table.column("homonyms").to_pylist())
    return {
        lemma: tuple(item for item in raw.split("|") if item)
        for lemma, raw in zip(lemmas, homonyms, strict=True)
        if raw and raw != EMPTY_CELL
    }


def load_words_and_lemma_masks(
    words_path: Path,
) -> tuple[frozenset[str], dict[str, int]]:
    """Read all words and accepted lemma masks in one pass."""
    if not words_path.is_file():
        msg = (
            f"Required input stage file not found: {words_path}. "
            "Run the preceding stage first."
        )
        raise FileNotFoundError(msg)
    index_path = words_path.with_name(LEMMA_INDEX_FILENAME)
    if index_path.is_file():
        words = frozenset(read_column_set(words_path, "word"))
        return words, read_lemma_index(index_path)
    accepted = sum(LEMMA_SOURCES)
    word_set: set[str] = set()
    masks: dict[str, int] = {}
    for word, listed in read_columns(words_path, ("word", "lemma_in")):
        word_set.add(word)
        mask = mask_from_csv(listed) & accepted
        if mask:
            masks[word] = mask
    return frozenset(word_set), masks


def load_lemma_masks(words_path: Path) -> dict[str, int]:
    """Map words that lemma sources list as lemmas to those sources."""
    if not words_path.is_file():
        msg = (
            f"Required input stage file not found: {words_path}. "
            "Run the preceding stage first."
        )
        raise FileNotFoundError(msg)
    index_path = words_path.with_name(LEMMA_INDEX_FILENAME)
    if index_path.is_file():
        return read_lemma_index(index_path)
    _, masks = load_words_and_lemma_masks(words_path)
    return masks


def open_tsv(
    stack: ExitStack,
    path: Path,
    columns: Sequence[str],
) -> TextIO:
    """Open ``path`` for writing in ``stack`` and write the header."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = stack.enter_context(
        path.open("w", encoding="utf-8", newline="\n")
    )
    handle.write("\t".join(columns) + "\n")
    return handle


def source_columns(
    columns: Sequence[str],
) -> tuple[tuple[int, ...], tuple[tuple[int, int], ...]]:
    """Return CSV source indices and flag ``(index, bit)`` pairs."""
    csv = tuple(
        i
        for i, col in enumerate(columns)
        if col == "sources" or col.endswith("_sources")
    )
    flags = tuple(
        (columns.index(source.column), int(source))
        for source in ALL_SOURCES
        if source.column in columns
    )
    return csv, flags


def read_source_masks(
    path: Path,
    keys: tuple[str, ...],
) -> dict[tuple[str, ...], int]:
    """Read row provenance keyed by columns, with legacy TSV support."""
    if not path.is_file():
        return {}
    header = read_tsv_header(path)
    csv, flags = source_columns(header)
    if not csv and not flags:
        return {}
    columns = (
        keys
        + tuple(header[i] for i in csv)
        + tuple(header[i] for i, _ in flags)
    )
    masks: dict[tuple[str, ...], int] = {}
    for row in read_columns(path, columns):
        key = row[: len(keys)]
        mask = masks.get(key, 0)
        values = row[len(keys) :]
        for value in values[: len(csv)]:
            mask |= mask_from_csv(value)
        for (_, bit), value in zip(flags, values[len(csv) :], strict=True):
            if value == "1":
                mask |= bit
        masks[key] = mask
    return masks
