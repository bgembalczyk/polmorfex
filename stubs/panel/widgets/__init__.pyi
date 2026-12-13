from collections.abc import Mapping, Sequence

from panel import Viewable

class RadioButtonGroup(Viewable):
    value: str

    def __init__(
        self,
        *,
        name: str = "",
        options: Sequence[str] = (),
        value: str = "",
        **params: object,
    ) -> None: ...

class Select(Viewable):
    value: str
    options: Sequence[str] | Mapping[str, str]

    def __init__(
        self,
        *,
        name: str = "",
        options: Sequence[str] | Mapping[str, str] = (),
        value: str = "",
        **params: object,
    ) -> None: ...

class TextInput(Viewable):
    value: str

    def __init__(
        self,
        *,
        name: str = "",
        placeholder: str = "",
        value: str = "",
        **params: object,
    ) -> None: ...

class Checkbox(Viewable):
    value: bool

    def __init__(
        self,
        *,
        name: str = "",
        value: bool = False,
        **params: object,
    ) -> None: ...
