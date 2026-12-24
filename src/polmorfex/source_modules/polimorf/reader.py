"""The reader of polimorf."""

from polmorfex.core.source_flags import SourceFlag
from polmorfex.source_modules._families.morfeusz.tab_reader import TabReader


class PolimorfReader(TabReader):
    """Reader for the PoliMorf inflectional dictionary."""

    source_id = "polimorf"
    source_flag = SourceFlag.POLIMORF
