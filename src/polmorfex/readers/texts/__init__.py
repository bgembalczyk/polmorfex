"""Reader classes for sources under ``data/sources/texts/``."""

from polmorfex.readers.texts.ban_pl_reader import BanPlReader
from polmorfex.readers.texts.constants import MTG_ENTRY, MTG_METADATA
from polmorfex.readers.texts.eight_tags_reader import EightTagsReader
from polmorfex.readers.texts.functions import wordpress_tokens
from polmorfex.readers.texts.mtg_sociolect_wojcik_reader import (
    MtgSociolectWojcikReader,
)
from polmorfex.readers.texts.ojikm_korpus_reader import OjikmKorpusReader
from polmorfex.readers.texts.polish_youth_slang_reader import (
    PolishYouthSlangReader,
)
from polmorfex.readers.texts.psychatog_mtg_slang_reader import (
    PsychatogMtgSlangReader,
)
from polmorfex.readers.texts.slangu_pl_reader import SlanguPlReader

__all__ = [
    "MTG_ENTRY",
    "MTG_METADATA",
    "BanPlReader",
    "EightTagsReader",
    "MtgSociolectWojcikReader",
    "OjikmKorpusReader",
    "PolishYouthSlangReader",
    "PsychatogMtgSlangReader",
    "SlanguPlReader",
    "wordpress_tokens",
]
