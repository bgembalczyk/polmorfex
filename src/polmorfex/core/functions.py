"""Functions shared by several ``polmorfex.core`` packages."""


def split_tsv_line(line: str) -> list[str]:
    """Split a TSV ``line`` into cells, dropping its line ending."""
    return line.rstrip("\r\n").split("\t")
