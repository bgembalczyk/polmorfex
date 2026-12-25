"""Constants of the ``lifted_tables`` stage."""

SEPARATOR = "."
GROUP_SEPARATOR = "||"
FEATURE_SEPARATOR = "|"
LISTS_KEY = "list_columns"
DEPTHS_KEY = "list_depths"
NULLABLE_KEY = "nullable_lists"
OBJECTS_KEY = "object_columns"
FEATURES_KEY = "feature_columns"
LABELLED_KEY = "labelled_columns"
LABEL_VALUES = ("text", "html")
ESCAPED_KEY = "escaped_columns"

__all__ = [
    "DEPTHS_KEY",
    "ESCAPED_KEY",
    "FEATURES_KEY",
    "FEATURE_SEPARATOR",
    "GROUP_SEPARATOR",
    "LABELLED_KEY",
    "LABEL_VALUES",
    "LISTS_KEY",
    "NULLABLE_KEY",
    "OBJECTS_KEY",
    "SEPARATOR",
]
