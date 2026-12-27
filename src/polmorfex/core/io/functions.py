"""Reading and writing helpers for stage TSV and YAML files."""

import hashlib
from typing import TYPE_CHECKING, cast

import yaml

from polmorfex.core.io.constants import SAMPLE_PREFIX
from polmorfex.core.io.types import YAML_DUMPER, YamlValue
from polmorfex.core.paths import SUMMARY_FILENAME

if TYPE_CHECKING:
    from collections.abc import (
        Mapping,
    )
    from pathlib import Path


def thinning_hash(key: str) -> int:
    """Return the stable hash that orders rows when a sample is cut."""
    digest = hashlib.blake2b(
        key.lower().encode(),
        digest_size=8,
        person=b"sample-thin",
    ).digest()
    return int.from_bytes(digest)


def sample_path_of(path: Path) -> Path:
    """Return the path of the public sample kept beside ``path``."""
    return path.with_name(f"{SAMPLE_PREFIX}{path.name}")


def prepare_output_dir(output_dir: Path) -> Path:
    """Prepare the private stage output and return its summary path.

    The public stage wrapper publishes the directory after completion.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    summary_path = output_dir / SUMMARY_FILENAME
    summary_path.unlink(missing_ok=True)
    sample_path_of(summary_path).unlink(missing_ok=True)
    return summary_path


def load_yaml(text: str | bytes) -> YamlValue:
    """Parse ``text`` using LibYAML ``CSafeLoader`` when available."""
    if hasattr(yaml, "CSafeLoader"):
        return cast("YamlValue", yaml.load(text, Loader=yaml.CSafeLoader))
    return cast("YamlValue", yaml.safe_load(text))


def dump_yaml(data: object) -> str:
    """Serialize ``data`` with LibYAML ``CSafeDumper`` if available."""
    return yaml.dump(
        data,
        Dumper=YAML_DUMPER,
        sort_keys=False,
        allow_unicode=True,
    )


def write_yaml(path: Path, data: Mapping[str, object]) -> None:
    """Write ``data`` to ``path`` as a YAML file."""
    path.write_text(dump_yaml(dict(data)), encoding="utf-8")


def write_summary_yaml(
    summary_path: Path,
    summary: Mapping[str, object],
    public_keys: tuple[str, ...] = (),
) -> None:
    """Write ``summary`` as a ``SUMMARY.yaml``."""
    write_yaml(summary_path, dict(summary))
    samples: dict[str, object] = {}

    def collect(value: object) -> None:
        """Collect sample entries from the summary recursively."""
        if isinstance(value, dict):
            for key, child in value.items():
                if key == "sample_file" and isinstance(child, dict):
                    samples[child["path"]] = child
                else:
                    collect(child)
        elif isinstance(value, list):
            for child in value:
                collect(child)

    collect(dict(summary))
    sample = {
        "stage": summary["stage"],
        **{key: summary[key] for key in public_keys},
        "tables": dict(sorted(samples.items())),
    }
    write_yaml(sample_path_of(summary_path), sample)
