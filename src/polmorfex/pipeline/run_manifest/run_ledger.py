"""Ledger validating dependencies and publishing stage manifests."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from polmorfex.core.io import dump_yaml
from polmorfex.core.io.constants import RUN_MANIFEST_FILENAME
from polmorfex.core.paths import SUMMARY_FILENAME
from polmorfex.core.source_flags import Capability, sources_with
from polmorfex.pipeline.run_manifest.constants import (
    SCHEMA_VERSION,
)
from polmorfex.pipeline.run_manifest.functions import (
    code_fingerprint,
    declared_outputs,
    manifest_fingerprints,
    output_hashes,
    raw_files,
    read_yaml,
    source_fingerprints,
    value_digest,
)

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.pipeline.run_manifest.dataclasses import StageSpec
    from polmorfex.sources import SourceManifest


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
            affix_sources = sources_with(Capability.AFFIX_LISTS)
            selected = [
                manifest
                for manifest in self.manifests
                if manifest.source_id in affix_sources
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
        summary_path.write_text(dump_yaml(summary), encoding="utf-8")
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
            dump_yaml(manifest), encoding="utf-8"
        )

    def published(self, index: int) -> None:
        """Remember an execution after atomic publication succeeds."""
        spec = self.specs[index]
        manifest = read_yaml(spec.path / RUN_MANIFEST_FILENAME)
        self._validated[index] = manifest["fingerprint"]
