"""Tests refusing stage outputs overlapping the downloads directory."""

from dataclasses import dataclass
from pathlib import Path

import pytest

from polmorfex.core.io import atomic_stage
from polmorfex.core.paths import DEFAULT_DOWNLOADS_DIR


@dataclass(frozen=True)
class GuardOptions:
    """Options of the guard demo stage."""

    output_dir: Path


def write_marker(options: GuardOptions | None) -> Path:
    """Write a marker file into the pending directory."""
    assert options is not None
    marker = options.output_dir / "result.txt"
    marker.write_text("done\n", encoding="utf-8")
    return marker


@pytest.mark.parametrize(
    "relative",
    [
        "data/downloads",  # downloads directory itself
        "data/downloads/etap",  # subdirectory of downloads
        "data",  # parent of downloads
    ],
)
def test_stage_refuses_outputs_over_downloads(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    relative: str,
) -> None:
    """Outputs equal to, inside, or above downloads are refused."""
    monkeypatch.chdir(tmp_path)
    downloads = tmp_path / DEFAULT_DOWNLOADS_DIR
    downloads.mkdir(parents=True)
    keep = downloads / "keep.bin"
    keep.write_text("keep\n", encoding="utf-8")

    def factory() -> GuardOptions:
        return GuardOptions(Path(relative))

    stage = atomic_stage(factory)(write_marker)
    with pytest.raises(ValueError, match="downloads"):
        stage()
    assert keep.read_text(encoding="utf-8") == "keep\n"
    assert sorted(path.name for path in downloads.iterdir()) == ["keep.bin"]


def test_stage_publishes_output_outside_downloads(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A stage output elsewhere is still published."""
    monkeypatch.chdir(tmp_path)
    downloads = tmp_path / DEFAULT_DOWNLOADS_DIR
    downloads.mkdir(parents=True)
    (downloads / "keep.bin").write_text("keep\n", encoding="utf-8")

    def factory() -> GuardOptions:
        return GuardOptions(Path("data/stages/demo"))

    stage = atomic_stage(factory)(write_marker)
    stage()
    demo = tmp_path / "data" / "stages" / "demo"
    assert (demo / "result.txt").is_file()
    assert (downloads / "keep.bin").read_text(encoding="utf-8") == "keep\n"
