from collections.abc import Callable
from pathlib import Path

from panel import widgets as widgets

class Viewable:
    def save(
        self,
        filename: str | Path,
        *,
        title: str | None = None,
        resources: object = None,
        embed: bool = False,
    ) -> None: ...

class Row(Viewable):
    objects: list[object]

    def __init__(self, *objects: object, **params: object) -> None: ...

class Column(Viewable):
    objects: list[object]

    def __init__(self, *objects: object, **params: object) -> None: ...

class Tabs(Viewable):
    def __init__(
        self,
        *objects: tuple[str, object],
        dynamic: bool = False,
        **params: object,
    ) -> None: ...

class Pane(Viewable): ...

def extension(*args: str, **params: object) -> None: ...
def bind(
    function: Callable[..., object],
    *args: object,
    **kwargs: object,
) -> object: ...
def serve(
    panels: object,
    *,
    port: int = 0,
    show: bool = True,
    title: str | None = None,
    **kwargs: object,
) -> object: ...
