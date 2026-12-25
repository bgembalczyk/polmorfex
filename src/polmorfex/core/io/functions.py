"""Reading and writing helpers for stage TSV and YAML files."""

import hashlib
from typing import TYPE_CHECKING, cast

import pyarrow as pa
import pyarrow.csv as pacsv
import yaml

from polmorfex.core.functions import split_tsv_line
from polmorfex.core.io.arrow_tsv_options import ArrowTsvOptions
from polmorfex.core.io.constants import SAMPLE_PREFIX
from polmorfex.core.io.types import YAML_DUMPER, YamlValue
from polmorfex.core.paths import SUMMARY_FILENAME

if TYPE_CHECKING:
    from collections.abc import (
        Iterator,
        Mapping,
        Sequence,
    )
    from pathlib import Path


def thinning_hash(key: str) -> int:
    """Return the stable hash that orders rows when a sample is cut."""
    digest = hashlib.blake2b(
        key.lower().encode(),
        digest_size=8,
        person=b"sample-thin",
    ).digest()
    return int.from_bytes(digest)


def sample_path_of(path: Path) -> Path:
    """Return the path of the public sample kept beside ``path``."""
    return path.with_name(f"{SAMPLE_PREFIX}{path.name}")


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
        """Collect sample entries from the summary recursively."""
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
    with path.open(encoding="utf-8") as handle:
        return split_tsv_line(handle.readline())


def arrow_tsv_options(
    tsv_path: Path,
    names: Sequence[str],
) -> ArrowTsvOptions:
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
        null_values=[],
    )
    return ArrowTsvOptions(parse=parse_opts, convert=convert_opts)


def read_tsv_batches_arrow(
    tsv_path: Path,
    names: Sequence[str],
    constants: Mapping[str, str] | None = None,
) -> Iterator[pa.RecordBatch]:
    """Stream selected TSV columns as Arrow ``RecordBatch``es.

    A column of ``constants`` is not in the file; each of its cells is
    the value given there.
    """
    fill = {
        name: cell for name, cell in (constants or {}).items() if name in names
    }
    if fill:
        stored = [name for name in names if name not in fill]
        for batch in read_tsv_batches_arrow(tsv_path, stored):
            full = batch
            for name, cell in fill.items():
                full = full.append_column(
                    name, pa.array([cell] * batch.num_rows, pa.string())
                )
            yield full
        return
    options = arrow_tsv_options(tsv_path, names)
    read_opts = pacsv.ReadOptions(
        use_threads=False,
        block_size=4 * 1024 * 1024,
    )
    try:
        with pacsv.open_csv(
            tsv_path,
            read_options=read_opts,
            parse_options=options.parse,
            convert_options=options.convert,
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
        cols = [str_column(batch, name) for name in names]
        yield from zip(*cols, strict=True)


def str_column(batch: pa.RecordBatch | pa.Table, name: str) -> list[str]:
    """Return one column of ``batch`` as a list of strings."""
    return cast("list[str]", batch.column(name).to_pylist())
