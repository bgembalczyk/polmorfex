from collections.abc import Sequence

import pandas as pd

class Element:
    def opts(self, *args: object, **kwargs: object) -> Element: ...
    def __mul__(self, other: Element) -> Overlay: ...
    def __add__(self, other: Element) -> Layout: ...

class Overlay(Element): ...
class Layout(Element): ...

class Nodes(Element):
    def __init__(
        self,
        data: pd.DataFrame,
        kdims: Sequence[str] | None = None,
        vdims: Sequence[str] | None = None,
        **params: object,
    ) -> None: ...

class Points(Element):
    def __init__(
        self,
        data: pd.DataFrame,
        kdims: Sequence[str] | None = None,
        vdims: Sequence[str] | None = None,
        **params: object,
    ) -> None: ...

class Labels(Element):
    def __init__(
        self,
        data: pd.DataFrame,
        kdims: Sequence[str] | None = None,
        vdims: Sequence[str] | None = None,
        **params: object,
    ) -> None: ...

class Table(Element):
    def __init__(
        self,
        data: pd.DataFrame,
        kdims: Sequence[str] | None = None,
        vdims: Sequence[str] | None = None,
        **params: object,
    ) -> None: ...

class Graph(Element):
    def __init__(
        self,
        data: tuple[pd.DataFrame, Nodes],
        kdims: Sequence[str] | None = None,
        vdims: Sequence[str] | None = None,
        **params: object,
    ) -> None: ...

def extension(*args: str, **params: object) -> None: ...
