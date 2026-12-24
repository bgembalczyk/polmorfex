"""Ratchet validation and surgical ``SOURCE.yaml`` manifest updates."""

import json
import re
import tempfile
from pathlib import Path

from polmorfex.sources.source_error import SourceError

PATH_LINE_RE = re.compile(r"^(?P<indent>\s*)-\s+path:\s*(?P<path>.+?)\s*$")
FIELD_LINE_RE = re.compile(
    r"^(?P<indent>\s*)(?P<key>[a-zA-Z0-9_]+):(?P<rest>.*)$"
)


def count_and_validate_jsonl(
    file_path: Path, required_columns: tuple[str, ...]
) -> int:
    """Count JSON objects in a JSONL file and check required columns."""
    count = 0
    required = set(required_columns)
    try:
        with file_path.open(encoding="utf-8") as handle:
            for line_no, raw in enumerate(handle, start=1):
                stripped = raw.strip()
                if not stripped:
                    continue
                record = json.loads(stripped)
                if not isinstance(record, dict):
                    msg = (
                        f"Expected JSON object on line {line_no} "
                        f"of {file_path}"
                    )
                    raise SourceError(msg)
                if required and not required.issubset(record):
                    missing = sorted(required - record.keys())
                    msg = (
                        f"Missing columns {missing} on line {line_no} "
                        f"of {file_path}"
                    )
                    raise SourceError(msg)
                count += 1
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        msg = f"Invalid JSONL output in {file_path}: {exc}"
        raise SourceError(msg) from exc
    return count


def validate_ratchet(
    *,
    source_id: str,
    item_path: str,
    actual_rows: int,
    expected_rows: int | None,
    allow_shrink: bool,
) -> None:
    """Reject empty or shrinking live snapshots unless allowed."""
    if actual_rows <= 0:
        msg = (
            f"Fetched snapshot for {source_id}/{item_path} is empty "
            "(0 rows); refusing to overwrite"
        )
        raise SourceError(msg)
    if (
        expected_rows is not None
        and actual_rows < expected_rows
        and not allow_shrink
    ):
        msg = (
            f"Ratchet check failed for {source_id}/{item_path}: "
            f"fetched {actual_rows} rows, manifest expects at least "
            f"{expected_rows}. Inspect the upstream source or pass "
            "--allow-shrink to accept the smaller snapshot."
        )
        raise SourceError(msg)


MIN_QUOTED_LEN = 2


def _strip_yaml_quotes(raw: str) -> str:
    """Remove simple surrounding YAML quotes from a scalar."""
    if (
        len(raw) >= MIN_QUOTED_LEN
        and raw[0] == raw[-1]
        and raw[0] in {"'", '"'}
    ):
        return raw[1:-1]
    return raw


def _locate_file_block(lines: list[str], item_path: str) -> tuple[int, int]:
    """Return ``[start, end)`` line indices for ``item_path`` entry."""
    start = -1
    item_indent = 0
    for idx, line in enumerate(lines):
        match = PATH_LINE_RE.match(line)
        if match and _strip_yaml_quotes(match.group(2)) == item_path:
            start = idx
            item_indent = len(match.group(1))
            break
    if start < 0:
        msg = f"Could not find '- path: {item_path}' entry in manifest"
        raise SourceError(msg)

    end = len(lines)
    for idx in range(start + 1, len(lines)):
        line = lines[idx]
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip(" "))
        if indent <= item_indent:
            end = idx
            break
    return start, end


def update_manifest_file_entry(
    manifest_path: Path,
    item_path: str,
    *,
    sha256: str,
    size_bytes: int,
    rows: int | None = None,
) -> None:
    """Update ``sha256``, ``bytes`` and ``rows`` in ``SOURCE.yaml``."""
    original = manifest_path.read_text(encoding="utf-8")
    lines = original.splitlines(keepends=True)
    start, end = _locate_file_block(lines, item_path)
    replacements: dict[str, str] = {
        "sha256": sha256,
        "bytes": str(size_bytes),
    }
    if rows is not None:
        replacements["rows"] = str(rows)

    updated_keys: set[str] = set()
    for idx in range(start + 1, end):
        match = FIELD_LINE_RE.match(lines[idx].rstrip("\r\n"))
        if not match:
            continue
        indent, key, _rest = match.groups()
        if key in replacements and key not in updated_keys:
            ending = "\r\n" if lines[idx].endswith("\r\n") else "\n"
            lines[idx] = f"{indent}{key}: {replacements[key]}{ending}"
            updated_keys.add(key)

    new_content = "".join(lines)
    if new_content == original:
        return
    with tempfile.TemporaryDirectory(dir=manifest_path.parent) as tmp_dir:
        tmp_path = Path(tmp_dir) / manifest_path.name
        tmp_path.write_text(new_content, encoding="utf-8")
        tmp_path.replace(manifest_path)
