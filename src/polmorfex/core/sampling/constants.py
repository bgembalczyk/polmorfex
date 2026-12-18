"""Format strings describing the sample selection."""

ITEM_SELECTION_FMT = "blake2b({item}.lower()) % {modulus} == 0"
PAIR_SELECTION_FMT = "blake2b(word + tab + base_lemma) % {} == 0"
