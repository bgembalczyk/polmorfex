"""Loading and validation of ``SOURCE.yaml`` manifests."""

from pathlib import Path

from polmorfex.sources.constants import REFERENCE_STEMS


def is_reference_file(declared_path: str) -> bool:
    """Tell whether a declared file is a reference, not a data file."""
    path = Path(declared_path)
    return path.suffix.lower() == ".pdf" or path.stem.lower() in (
        REFERENCE_STEMS
    )


def raw_source_path(path: Path) -> Path:
    """Use a locally unpacked dictionary if its archive is absent."""
    if not path.is_file() and path.name.endswith((".tab.gz", ".jsonl.gz")):
        return path.with_suffix("")
    return path
