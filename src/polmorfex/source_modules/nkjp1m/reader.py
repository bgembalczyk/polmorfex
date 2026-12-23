"""Reader for the NKJP1M manually annotated corpus."""

import json
from typing import TYPE_CHECKING, override

from polmorfex.core.source_flags import SourceFlag
from polmorfex.readers.base import Entry, Parser, tag_pos_meta
from polmorfex.readers.lexical.source_input_reader import SourceInputReader
from polmorfex.source_modules.nkjp1m.parsers import parse_nkjp

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator


class Nkjp1mReader(SourceInputReader):
    """Reader for the NKJP1M manually annotated corpus."""

    source_id = "nkjp1m"
    source_flag = SourceFlag.NKJP1M
    file_suffix = ".jsonl.gz"
    chunk_divisor = 4

    @classmethod
    @override
    def input_parser(cls) -> Parser:
        """Return ``parse_nkjp``."""
        return parse_nkjp

    @staticmethod
    def parse_entry(
        form: str, lemma: str, tag: str, rich_tag: str | None
    ) -> Entry:
        """Normalize one token and its optional rich annotation."""
        base, _, homonym = lemma.partition(":")
        meta = tag_pos_meta(rich_tag) if rich_tag is not None else 0
        return Entry(
            form,
            base,
            tag,
            token=True,
            inflection=((base,), meta, tag if rich_tag is None else rich_tag),
            homonym=homonym,
        )

    @staticmethod
    def parse_entries(lines_iter: Iterable[str]) -> Iterator[Entry]:
        """Read token entries from NKJP1M JSON lines."""
        for line in lines_iter:
            if not line:
                continue
            sentence = json.loads(line)
            tags = sentence.get("tags") or [""] * len(sentence["tokens"])
            rich_tags = sentence.get("tags") or sentence.get("poses")
            for form, lemma, tag, rich_tag in zip(
                sentence["tokens"],
                sentence["lemmas"],
                tags,
                rich_tags if rich_tags is not None else tags,
                strict=True,
            ):
                yield Nkjp1mReader.parse_entry(
                    form,
                    lemma,
                    tag,
                    rich_tag if rich_tags is not None else None,
                )

    @override
    def read(self) -> Iterator[Entry]:
        """Yield NKJP1M entries from ``self.source_input``."""
        return self.source_input.parse_with(self.parse_entries)
