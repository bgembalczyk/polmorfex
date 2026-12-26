"""Specification of a dictionary column for forms cleanup."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DictionaryColumnSpec:
    """Rule replacing repeated values with dictionary IDs.

    The values are JSON, or plain text if ``json_encoded`` is false.
    """

    column: str
    table_name: str
    key_column: str = "schema_id"
    value_column: str = ""
    element_wise: bool = False
    sort_element_ids: bool = False
    share_with_splits: bool = False
    table_part: str = ""
    implicit_tag: str = ""
    sorted_list: bool = False
    dedup_slot_tags: bool = False
    json_encoded: bool = True

    @property
    def dict_value_column(self) -> str:
        """Return the value column name stored in the dictionary TSV."""
        return self.value_column or self.column
