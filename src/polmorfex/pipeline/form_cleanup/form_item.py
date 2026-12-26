"""Single inflection-form item of a forms cell."""

from typing import Protocol


class FormItem(Protocol):
    """Form item moved out of ``forms.*`` at ``form_index``."""

    @property
    def form_index(self) -> int:
        """Return the original index in ``forms.*``."""

    @property
    def form(self) -> object:
        """Return the moved ``forms.form`` value."""

    @property
    def source(self) -> object:
        """Return the moved ``forms.source`` value."""

    @property
    def tags(self) -> object:
        """Return the moved ``forms.tags`` value."""
