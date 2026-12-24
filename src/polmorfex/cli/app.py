"""The ``cyclopts`` application and its command table."""

from cyclopts import App, Parameter

from polmorfex.cli.commands import (
    cmd_base_lemmas,
    cmd_detect_compounds,
    cmd_fetch,
    cmd_morph_inventory,
    cmd_parse_sources,
    cmd_raw_sources,
    cmd_run,
    cmd_segment_derivations,
    cmd_segment_inflections,
    cmd_source_words,
    cmd_verify,
    cmd_word_relations,
    cmd_words,
)
from polmorfex.constants import PATHS_NOTE

app = App(
    name="polmorfex",
    help="Manage sources and build Polish morphological datasets.",
    help_epilogue=PATHS_NOTE,
    default_parameter=Parameter(negative=""),
    result_action="return_value",
)

# (handler, command name, legacy aliases, help text)
_COMMANDS = (
    (
        cmd_fetch,
        "fetch",
        (),
        "Download external sources and verify checksums.",
    ),
    (
        cmd_verify,
        "verify",
        (),
        "Verify checksums of declared source files.",
    ),
    (
        cmd_raw_sources,
        "raw-sources",
        ("stage00a",),
        "Export source-native records with all available fields.",
    ),
    (
        cmd_source_words,
        "source-words",
        ("stage00b",),
        "Copy the Stage 00a tables as tab-separated tables.",
    ),
    (
        cmd_parse_sources,
        "normalize-sources",
        ("stage00c", "parse-sources", "stage00", "stage0"),
        "Normalize the native Stage 00b word tables.",
    ),
    (
        cmd_words,
        "words",
        ("stage01",),
        "Collect every word of every source with its metadata.",
    ),
    (
        cmd_word_relations,
        "word-relations",
        ("stage02",),
        "Build inflection, derivation, and ambiguous tables.",
    ),
    (
        cmd_base_lemmas,
        "base-lemmas",
        ("stage03a",),
        "Collect the base lemmas from the word list.",
    ),
    (
        cmd_segment_derivations,
        "segment-derivations",
        ("stage03b",),
        "Split derivational word pairs into morphs.",
    ),
    (
        cmd_detect_compounds,
        "detect-compounds",
        ("stage03c",),
        "List segmented words and detect interfix compounds.",
    ),
    (
        cmd_segment_inflections,
        "segment-inflections",
        ("stage03d",),
        (
            "Segment inflections without stem alternations and propagate "
            "derivational/compound cuts."
        ),
    ),
    (
        cmd_morph_inventory,
        "morph-inventory",
        ("stage04",),
        (
            "Build unified word-to-morph decompositions and rich "
            "per-morph-type inventory tables."
        ),
    ),
    (
        cmd_run,
        "run",
        (),
        "Run an inclusive range of pipeline stages.",
    ),
)

for _handler, _name, _aliases, _help in _COMMANDS:
    app.command(
        _handler,
        name=_name,
        alias=_aliases,
        help=_help,
        help_epilogue=PATHS_NOTE,
    )
