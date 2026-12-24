"""The reader of sgjp."""

from polmorfex.core.source_flags import SourceFlag
from polmorfex.source_modules._families.morfeusz.tab_reader import TabReader


class SgjpReader(TabReader):
    """Reader for the SGJP inflectional dictionary."""

    source_id = "sgjp"
    source_flag = SourceFlag.SGJP
