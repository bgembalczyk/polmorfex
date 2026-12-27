"""Row type and helpers for relational etymology links."""

import json
from dataclasses import dataclass

from polmorfex.core.io import (
    json_text,
)
from polmorfex.pipeline.etymology_cleanup.constants import (
    _ANCHOR_SEPARATOR,
    _MERGE_ARG2,
    RECONSTRUCTION_PREFIX,
)
from polmorfex.pipeline.etymology_cleanup.functions import (
    default_link_page,
    link_anchor,
)


@dataclass(frozen=True, slots=True)
class EtymologyLinkRow:
    """One relational row extracted from ``etymology_links``."""

    link_index: int
    display: str
    page: str
    anchor: str

    @property
    def without_language(self) -> bool:
        """Return whether neither anchor nor page name a language."""
        return not self.anchor and not self.page.startswith(
            RECONSTRUCTION_PREFIX
        )

    def split_anchor(self) -> tuple[str, str]:
        """Return the language and sense which the link names."""
        if self.anchor:
            lang, _, sense = self.anchor.partition(_ANCHOR_SEPARATOR)
            lang, sense = lang.replace("_", " "), sense.replace("_", " ")
        else:
            name = self.page.removeprefix(RECONSTRUCTION_PREFIX)
            lang, sense = name.partition("/")[0], ""
        if link_anchor(self.page, lang, sense) != self.anchor:
            msg = f"Anchor {self.anchor!r} of {self.page!r} is not splittable"
            raise ValueError(msg)
        return lang, sense

    def to_cells(self, record_row: int) -> tuple[str, ...]:
        """Format this link entry as a TSV row tuple."""
        lang, sense = self.split_anchor()
        default = default_link_page(self.display, lang)
        page = "" if self.display and self.page == default else self.page
        return (
            str(record_row),
            str(self.link_index),
            json_text(self.display),
            *(json_text(v) if v else "" for v in (page, lang, sense)),
        )

    def to_deferred_cells(self, record_row: int) -> tuple[str, ...]:
        """Format this link entry with its anchor left whole."""
        page = "" if self.display == self.page else self.page
        return (
            str(record_row),
            str(self.link_index),
            json_text(self.display),
            *(json_text(v) if v else "" for v in (page, self.anchor)),
        )


def extract_etymology_links(cell: str) -> tuple[EtymologyLinkRow, ...]:
    """Parse JSON ``etymology_links`` cell into relational rows."""
    if not cell or cell == "[]":
        return ()
    items = json.loads(cell)
    if not isinstance(items, list):
        msg = f"Expected JSON list for etymology_links, got {cell!r}"
        raise TypeError(msg)
    rows: list[EtymologyLinkRow] = []
    for idx, item in enumerate(items):
        if (
            not isinstance(item, list)
            or len(item) != _MERGE_ARG2
            or not all(isinstance(x, str) for x in item)
        ):
            msg = f"Unexpected etymology_links item: {item!r}"
            raise ValueError(msg)
        display, target = item
        page, _, anchor = target.partition("#")
        rows.append(
            EtymologyLinkRow(
                link_index=idx, display=display, page=page, anchor=anchor
            )
        )
    return tuple(rows)
