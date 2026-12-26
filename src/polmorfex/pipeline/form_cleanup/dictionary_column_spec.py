"""Specification of a dictionary column for forms cleanup."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DictionaryColumnSpec:
    """Rule replacing repeated values with dictionary IDs.

    The values are JSON, or plain text if ``json_encoded`` is false.
    With ``split_into`` each value is a JSON list, and the dictionary
    stores its items in those columns.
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
    split_into: tuple[str, ...] = ()

    @property
    def dict_value_column(self) -> str:
        """Return the value column name stored in the dictionary TSV."""
        return self.value_column or self.column

    @property
    def stored_columns(self) -> tuple[str, ...]:
        """Return the columns of the values in the dictionary TSV."""
        return self.split_into or (self.dict_value_column,)
