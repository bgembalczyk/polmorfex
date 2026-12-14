from collections.abc import Sequence
from pathlib import Path

def dependency_state(
    widgets: Sequence[object] | object | None,
    drop_defaults: bool = True,
) -> dict[str, object]: ...
def embed_minimal_html(
    fp: str | Path,
    views: Sequence[object] | object,
    title: str = ...,
    template: str | None = None,
    *,
    drop_defaults: bool = True,
    state: dict[str, object] | None = None,
    indent: int | None = 2,
) -> None: ...
