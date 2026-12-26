"""Phrase class of the Kaikki PL related cleanup package."""

from dataclasses import dataclass

from polmorfex.core.io import json_text


@dataclass(frozen=True, slots=True)
class RelatedPhrase:
    """One untagged phrase of ``related_phrases.tsv``."""

    word: str
    sense_index_code: str

    def to_cells(self, record_row: int) -> tuple[str, ...]:
        """Format this phrase as a TSV row tuple."""
        return (str(record_row), json_text(self.word), self.sense_index_code)
