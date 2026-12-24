"""The ``cyclopts`` application and its command table."""

from cyclopts import App, Parameter

from polmorfex.cli.commands import cmd_run
from polmorfex.constants import PATHS_NOTE

app = App(
    name="polmorfex",
    help="Manage sources and build Polish morphological datasets.",
    help_epilogue=PATHS_NOTE,
    default_parameter=Parameter(negative=""),
    result_action="return_value",
)

app.command(
    cmd_run,
    name="run",
    help="Run an inclusive range of pipeline stages.",
    help_epilogue=PATHS_NOTE,
)
