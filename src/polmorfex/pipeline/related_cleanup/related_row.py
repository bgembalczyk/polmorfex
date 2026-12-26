"""Row class of the Kaikki PL related cleanup package."""

from dataclasses import dataclass

from polmorfex.core.io import json_text


@dataclass(frozen=True, slots=True)
class RelatedRow:
    """One normalized row of ``related.tsv``."""

    relation: str
    word: str
    tags_json: str
    sense_index_code: str

    def to_cells(self, record_row: int, tags_id: str) -> tuple[str, ...]:
        """Format this entry as a TSV row tuple."""
        return (
            str(record_row),
            self.relation,
            json_text(self.word),
            tags_id,
            self.sense_index_code,
        )
