"""Helpers for Stage 00c entries and Parquet reading."""

import shutil
from typing import TYPE_CHECKING, cast, get_args, get_origin, get_type_hints

import pyarrow.parquet as pq

from polmorfex.pipeline.lifted_tables.row import Row
from polmorfex.pipeline.nested_columns import is_record, unwrapped
from polmorfex.pipeline.normalized_words import Normalized
from polmorfex.pipeline.raw_sources import RawSources, RawSourcesOptions
from polmorfex.pipeline.source_words import SourceWords, SourceWordsOptions
from polmorfex.pipeline.source_words.raw_source import RawSource
from polmorfex.readers import Entry
from polmorfex.readers.base.entry import (
    Analysis,
    Context,
    Feature,
    Morph,
    Part,
    Relation,
    Sense,
)
from polmorfex.sources import SourceManifest
from tests.helpers.constants import SOURCES_DIR
from tests.helpers.manifests import load_yaml_mapping, write_manifest

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

ORIGIN = Row({"source_table": "records", "source_field": "form"})


def full_entry() -> Entry:
    """Return an entry with every kind of nested value."""
    analysis = Analysis(
        "kupić",
        pos="praet",
        tag="praet:sg:f:perf",
        features=(Feature("Case", "Nom"),),
    )
    return Entry(
        "kupiłam",
        "kupić",
        analyses=(analysis, Analysis("kupić", tag="x")),
        parts=(Part("kupiła", 0, 6, analyses=(analysis,)), Part("m", 6, 7)),
        context=Context(sentence=3, no_space_after=True),
        morphs=(Morph("kup", 0, 3, (0, 1, 2)), Morph("iła", 3, 6, (3, 4, 5))),
        senses=(Sense(id="1.1", glosses=("to buy",), form_of=("kupić",)),),
        relations=(Relation("a", "b", "synonym", sense="1.1"),),
        source_qualifiers="a,b|c",
    )


def staged(
    source_id: str, paths: Sequence[Path], tmp_path: Path
) -> list[Entry]:
    """Return the flat fields of the entries of ``paths`` after 00c.

    Rows that are neither a word nor a link (an affix, a synset, a
    sense relation) are left out.
    """
    sources_dir = tmp_path / "staged_sources"
    directory = sources_dir / "lexical" / source_id
    directory.mkdir(parents=True)
    files = [path.name for path in paths]
    for path in paths:
        shutil.copyfile(path, directory / path.name)
    password = tmp_path / "password.txt"
    if password.exists():
        shutil.copyfile(password, directory / password.name)
    write_manifest(directory, files, "git")
    raw = tmp_path / "raw"
    native = tmp_path / "native"
    RawSources.export(
        RawSourcesOptions(
            sources_dir=sources_dir,
            output_dir=raw,
            workers=1,
            source_ids=frozenset({source_id}),
        )
    )
    SourceWords.export(
        SourceWordsOptions(
            sources_dir=sources_dir, raw_dir=raw, output_dir=native
        )
    )
    summary = load_yaml_mapping((native / "SUMMARY.yaml").read_text("utf-8"))
    extracted = tmp_path / "extracted"
    extracted.mkdir()
    words = RawSource(
        native, source_id, summary["tables"][source_id]
    ).extract_words(extracted)
    actual = list(Normalized.normalize_words(source_id, Row.read(words)))
    flat = Entry._fields.index("homonym") + 1
    assert all(meta["source_table"] for _, meta in actual)
    return [
        Entry._make((*entry[:flat], *Entry("")[flat:]))
        for entry, _ in actual
        if entry.form or entry.links
    ]


def read(source_id: str, tmp_path: Path, *contents: str) -> list[Entry]:
    """Read the entries of ``source_id`` from the given ``contents``."""
    (manifest,) = SOURCES_DIR.glob(f"*/{source_id}/SOURCE.yaml")
    files = SourceManifest.load(manifest).files
    paths = []
    for item, content in zip(files, contents, strict=True):
        paths.append(tmp_path / item.path)
        paths[-1].write_text(content, encoding="utf-8")
    return staged(source_id, paths, tmp_path)


def decoded(kind: object, value: object) -> object:
    """Rebuild a value of ``kind`` from what Arrow gives back."""
    base, optional = unwrapped(kind)
    if value is None:
        return None if optional else ()
    if get_origin(base) is tuple:
        item = get_args(base)[0]
        return tuple(decoded(item, v) for v in cast("list[object]", value))
    if is_record(base):
        hints = get_type_hints(base)
        data = cast("dict[str, object]", value)
        return base(
            **{
                name: decoded(hint, data[name])
                for name, hint in hints.items()
                if data.get(name) is not None
            }
        )
    return value


def read_entries(path: Path) -> list[Entry]:
    """Return the entries of ``path``, absent columns as defaults."""
    entries = []
    for row in pq.read_table(path).to_pylist():
        # ``links`` is stored as a struct of names; ``inflection`` is a
        # struct whose names are the fields of ``Inflection``.
        if "links" in row:
            row["links"] = tuple(
                tuple(link.values()) for link in row["links"] or ()
            )
        entries.append(cast("Entry", decoded(Entry, row)))
    return entries
