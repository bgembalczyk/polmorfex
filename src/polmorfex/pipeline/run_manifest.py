"""Provenance and validation for managed pipeline runs."""

import hashlib
import json
import sys
from dataclasses import dataclass, field, fields
from importlib.metadata import version
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml

from polmorfex.core.io.constants import RUN_MANIFEST_FILENAME
from polmorfex.core.paths import SUMMARY_FILENAME
from polmorfex.core.source_flags import Capability, sources_with
from polmorfex.sources import (
    compute_sha256,
    is_reference_file,
    raw_source_path,
    resolve_file_path,
)

if TYPE_CHECKING:
    from collections.abc import Iterable

    from _typeshed import DataclassInstance

    from polmorfex.sources import SourceManifest

SCHEMA_VERSION = 1
AFFIX_SOURCES = sources_with(Capability.AFFIX_LISTS)
PACKAGE = Path(__file__).resolve().parents[1]
# Include shared code plus the actual modules imported by each stage.
CODE_GROUPS = {
    "00a": ("raw_sources.py", "parsed_sources"),
    "00b": (
        "source_words.py",
        "word_extraction.py",
        "ccpl_table.py",
        "lifted_tables.py",
        "token_rows.py",
    ),
    "00c": (
        "parsed_sources",
        "parsed_parquet.py",
        "normalized_words",
        "word_extraction.py",
        "lifted_tables.py",
        "token_rows.py",
    ),
    "01": ("words", "parsed_sources", "parsed_parquet.py"),
    "02": (
        "word_relations",
        "relations",
        "relation_partition",
        "relation_tables",
        "polish_wfn",
        "words",
        "parsed_sources",
        "parsed_parquet.py",
    ),
    "03a": ("base_lemmas",),
    "03b": ("derivational_segmentation",),
    "03c": ("compound_detection",),
    "03d": ("inflectional_segmentation",),
    "04": (
        "morph_inventory",
        "morph_stats",
        "manual_segmentations",
        "word_extraction.py",
        "lifted_tables.py",
        "token_rows.py",
    ),
}


def value_digest(value: object) -> str:
    """Return the SHA-256 of ``value`` serialized as JSON."""
    encoded = json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def code_files(path: Path) -> Iterable[Path]:
    """Return the Python files under ``path``, or ``path`` itself."""
    return sorted(path.rglob("*.py")) if path.is_dir() else [path]


def code_fingerprint(stage: str) -> str:
    """Fingerprint stage code and shared working tree modules."""
    paths = [PACKAGE / "core", PACKAGE / "readers", PACKAGE / "sources.py"]
    paths.extend(PACKAGE / "pipeline" / name for name in CODE_GROUPS[stage])
    return value_digest(
        {
            file.relative_to(PACKAGE).as_posix(): compute_sha256(file)
            for path in paths
            for file in code_files(path)
        }
    )


def runtime_fingerprint() -> dict[str, str]:
    """Capture the interpreter and locked runtime dependencies."""
    runtime = {
        "python": sys.version,
        "pyyaml": version("PyYAML"),
        "pyarrow": version("pyarrow"),
        "duckdb": version("duckdb"),
    }
    for name in ("pyproject.toml", "uv.lock"):
        path = PACKAGE.parents[1] / name
        if path.is_file():
            runtime[name] = compute_sha256(path)
    return runtime


def stage_parameters(options: DataclassInstance) -> dict[str, object]:
    """Select semantic parameters, separating paths and worker count."""
    return {
        item.name: getattr(options, item.name)
        for item in fields(options)
        if not item.name.endswith("_dir")
        and item.name not in {"workers", "source_ids", "sources"}
    }


def manifest_fingerprints(
    manifests: Iterable[SourceManifest],
) -> dict[str, str]:
    """Hash source manifests, including licenses and versions."""
    return {
        manifest.source_id: compute_sha256(manifest.directory / "SOURCE.yaml")
        for manifest in manifests
    }


def source_fingerprints(
    manifests: Iterable[SourceManifest], downloads_dir: Path
) -> dict[str, str | None]:
    """Hash accessible inputs without requiring missing archives."""
    result: dict[str, str | None] = {}
    for manifest in manifests:
        for item in manifest.files:
            if is_reference_file(item.path):
                continue
            path = raw_source_path(
                resolve_file_path(manifest, item, downloads_dir)
            )
            result[f"{manifest.source_id}/{item.path}"] = (
                compute_sha256(path) if path.is_file() else None
            )
    return result


def output_hashes(directory: Path) -> dict[str, str]:
    """Map the output files of ``directory`` to their SHA-256."""
    return {
        path.relative_to(directory).as_posix(): compute_sha256(path)
        for path in sorted(directory.rglob("*"))
        if path.is_file() and path != directory / RUN_MANIFEST_FILENAME
    }


def read_yaml(path: Path) -> dict[str, Any]:
    """Read a YAML mapping, or raise ``ValueError`` if unusable."""
    try:
        value = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        msg = f"Missing or unreadable pipeline manifest: {path}"
        raise ValueError(msg) from exc
    if not isinstance(value, dict):
        msg = f"Invalid pipeline manifest: {path}"
        raise ValueError(msg)  # noqa: TRY004 - invalid serialized data
    return value


def declared_outputs(value: object) -> Iterable[tuple[str, str]]:
    """Yield the ``(path, sha256)`` pairs declared in ``value``."""
    if isinstance(value, dict):
        if isinstance(value.get("path"), str) and isinstance(
            value.get("sha256"), str
        ):
            yield value["path"], value["sha256"]
        for child in value.values():
            yield from declared_outputs(child)
    elif isinstance(value, list):
        for child in value:
            yield from declared_outputs(child)


def raw_files(summary: dict[str, Any]) -> dict[str, str]:
    """Map the raw input files of a summary to their SHA-256."""
    return {
        f"{source}/{name}": info["sha256"]
        for source, files in summary["input_files"].items()
        for name, info in files.items()
    }


@dataclass(frozen=True, slots=True)
class StageSpec:
    """Expected stage path, identity and execution settings."""

    stage: str
    path: Path
    parameters: dict[str, object]
    workers: int | None
    code: str


@dataclass(slots=True)
class RunLedger:
    """Validate dependencies and publish completed stage manifests."""

    specs: tuple[StageSpec, ...]
    dependencies: tuple[tuple[int, ...], ...]
    source_manifests: dict[str, str]
    source_files: dict[str, str | None]
    runtime: dict[str, str]
    manifests: tuple[SourceManifest, ...]
    downloads_dir: Path
    _validated: dict[int, str] = field(default_factory=dict, init=False)

    def check_dependencies(self, index: int) -> None:
        """Verify all transitive prerequisites of a stage."""
        for dependency in self.dependencies[index]:
            self.validate(dependency)

    def _expected(self, index: int) -> dict[str, object]:
        spec = self.specs[index]
        return {
            "schema_version": SCHEMA_VERSION,
            "state": "complete",
            "stage": spec.stage,
            "sources": sorted(self.source_manifests),
            "source_manifests": self.source_manifests,
            "code": spec.code,
            "runtime": self.runtime,
            "parameters": spec.parameters,
            "dependencies": {
                self.specs[dep].stage: self._validated[dep]
                for dep in self.dependencies[index]
            },
        }

    def _check_raw(self, recorded: object) -> None:
        if (
            not isinstance(recorded, dict)
            or recorded.keys() != self.source_files.keys()
        ):
            msg = "Stage 00a source file manifest mismatch; rerun Stage 00a"
            raise ValueError(msg)
        for name, digest in self.source_files.items():
            if digest is not None and recorded[name] != digest:
                msg = f"Stage 00a source changed: {name}; rerun Stage 00a"
                raise ValueError(msg)

    def validate(self, index: int) -> None:
        """Check identity, dependencies and actual output bytes."""
        if index in self._validated:
            return
        self.check_dependencies(index)
        spec = self.specs[index]
        try:
            manifest = read_yaml(spec.path / RUN_MANIFEST_FILENAME)
        except ValueError as exc:
            msg = f"Stage {spec.stage} has no valid run manifest; rerun it"
            raise ValueError(msg) from exc
        expected = self._expected(index)
        for key, value in expected.items():
            if manifest.get(key) != value:
                if key == "sources":
                    msg = (
                        f"Source configuration mismatch in Stage {spec.stage}"
                    )
                else:
                    msg = f"Stale Stage {spec.stage}: {key} mismatch; rerun it"
                raise ValueError(msg)
        if index == 0:
            self._check_raw(manifest.get("source_files"))
        outputs = output_hashes(spec.path)
        if SUMMARY_FILENAME not in outputs or outputs != manifest.get(
            "outputs"
        ):
            msg = f"Incomplete or modified Stage {spec.stage}; rerun it"
            raise ValueError(msg)
        fingerprint = manifest.pop("fingerprint", None)
        manifest.pop("execution", None)
        if fingerprint != value_digest(manifest):
            msg = f"Invalid fingerprint for Stage {spec.stage}; rerun it"
            raise ValueError(msg)
        self._validated[index] = fingerprint

    def _check_current_inputs(self, index: int) -> None:
        if manifest_fingerprints(self.manifests) != self.source_manifests:
            msg = (
                "Source manifests changed during execution; rerun the pipeline"
            )
            raise ValueError(msg)
        if self.specs[index].stage == "02":
            selected = [
                manifest
                for manifest in self.manifests
                if manifest.source_id in AFFIX_SOURCES
            ]
            current = source_fingerprints(selected, self.downloads_dir)
            if any(
                self.source_files[name] != digest
                for name, digest in current.items()
            ):
                msg = "Affix source changed during Stage 02; rerun Stage 00a"
                raise ValueError(msg)

    def finalize(self, index: int, pending: Path) -> None:
        """Write the completed manifest inside the unpublished stage."""
        spec = self.specs[index]
        self._check_current_inputs(index)
        if code_fingerprint(spec.stage) != spec.code:
            msg = f"Code changed while running Stage {spec.stage}; rerun it"
            raise ValueError(msg)
        summary_path = pending / SUMMARY_FILENAME
        summary = read_yaml(summary_path)
        summary["pipeline_sources"] = sorted(self.source_manifests)
        summary_path.write_text(
            yaml.safe_dump(summary, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
        payload = self._expected(index)
        if index == 0:
            files = raw_files(summary)
            self._check_raw(files)
            payload["source_files"] = files
        outputs = output_hashes(pending)
        for path, digest in declared_outputs(summary):
            if outputs.get(path) != digest:
                msg = f"Stage {spec.stage} has invalid output: {path}"
                raise ValueError(msg)
        payload["outputs"] = outputs
        manifest = {
            **payload,
            "fingerprint": value_digest(payload),
            "execution": {"workers": spec.workers},
        }
        (pending / RUN_MANIFEST_FILENAME).write_text(
            yaml.safe_dump(manifest, sort_keys=False, allow_unicode=True),
            encoding="utf-8",
        )

    def published(self, index: int) -> None:
        """Remember an execution after atomic publication succeeds."""
        spec = self.specs[index]
        manifest = read_yaml(spec.path / RUN_MANIFEST_FILENAME)
        self._validated[index] = manifest["fingerprint"]
