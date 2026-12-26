"""Row type and helpers for relational etymology links."""

from dataclasses import dataclass

from polmorfex.core.io import (
    json_text,
)
from polmorfex.pipeline.etymology_cleanup.constants import (
    _ANCHOR_SEPARATOR,
    RECONSTRUCTION_PREFIX,
)


def default_link_page(display: str, lang: str) -> str:
    """Return the page which a link with ``display`` usually names."""
    if display.startswith("*"):
        return f"{RECONSTRUCTION_PREFIX}{lang}/{display[1:]}"
    return display


def link_anchor(page: str, lang: str, sense: str) -> str:
    """Join ``lang`` and ``sense`` back into the anchor of ``page``."""
    if not sense and page.startswith(RECONSTRUCTION_PREFIX):
        return ""
    parts = [lang, sense] if sense else [lang]
    return _ANCHOR_SEPARATOR.join(part.replace(" ", "_") for part in parts)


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
