"""Type aliases of the ``relations`` stage."""

type Key = tuple[str, str, str]


type Outside = list[tuple[tuple[str, ...], list[str] | None, bool]]
