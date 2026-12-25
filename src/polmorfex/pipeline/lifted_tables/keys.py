"""The ``Keys`` class of the ``lifted_tables`` stage."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping


class Keys(dict[str, tuple[str, ...]]):
    """The lifted keys of a source, by the name of the column."""

    def kept_keys(
        self,
        skip: Mapping[str, tuple[str, ...]],
        drop: frozenset[str],
    ) -> Keys:
        """Return the keys of ``self`` that stay after skip and drop."""
        kept: dict[str, tuple[str, ...]] = {
            name: tuple(key for key in keys if key not in skip.get(name, ()))
            for name, keys in self.items()
            if name not in drop
        }
        return Keys(kept)
